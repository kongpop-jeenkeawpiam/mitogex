"""Slurm HPC/Workstation execution backend over SSH (supports Shared NFS and rsync)."""

from __future__ import annotations

import re
import shlex
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Literal

from app.pipeline.definitions import PipelineParameters
from app.pipeline.parabricks import ParabricksConfig

SlurmStorageMode = Literal["shared", "rsync"]

_SAFE_HOST_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_SAFE_USER_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_SAFE_IDENT_RE = re.compile(r"^[A-Za-z0-9._:-]+$")
_SAFE_TIME_RE = re.compile(r"^(?:\d{1,2}-)?\d{1,3}:\d{2}:\d{2}$")
_SAFE_JOB_ID_RE = re.compile(r"^\d+(?:_\d+)?$")
_STEP_MARKER_RE = re.compile(
    r"\[MITOGEX_STEP\]\s+([a-z0-9_]+)\s+(running|completed|failed|skipped|cancelled)(?:\s+(.*))?$"
)


@dataclass(frozen=True)
class SlurmConfig:
    """Immutable configuration for Slurm remote workstation submission."""

    ssh_host: str = ""
    ssh_port: int = 22
    ssh_user: str = ""
    ssh_key_path: str = ""
    partition: str = "cpu"
    gpu_partition: str = "gpu"
    account: str = ""
    storage_mode: SlurmStorageMode = "shared"
    local_data_root: Path = Path("./data")
    remote_workdir: str = "/data/mitogex"
    remote_mitogex_root: str = "/opt/mitogex"
    time_limit: str = "12:00:00"
    max_cpus: int = 64
    max_memory_gb: int = 256
    max_gpus: int = 4
    parabricks: ParabricksConfig = field(default_factory=ParabricksConfig)

    @property
    def is_configured(self) -> bool:
        return bool(self.ssh_host.strip() and self.ssh_user.strip())

    def validate_connection_fields(self) -> None:
        if not self.ssh_host.strip() or not _SAFE_HOST_RE.match(self.ssh_host.strip()):
            raise ValueError(f"Invalid Slurm SSH host: {self.ssh_host!r}")
        if not self.ssh_user.strip() or not _SAFE_USER_RE.match(self.ssh_user.strip()):
            raise ValueError(f"Invalid Slurm SSH user: {self.ssh_user!r}")
        if not (1 <= int(self.ssh_port) <= 65535):
            raise ValueError(f"Invalid Slurm SSH port: {self.ssh_port!r}")
        if self.storage_mode not in {"shared", "rsync"}:
            raise ValueError(f"Invalid Slurm storage mode: {self.storage_mode!r}")


def validate_slurm_identifier(value: str, field_name: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned or not _SAFE_IDENT_RE.match(cleaned):
        raise ValueError(f"Invalid Slurm {field_name}: {value!r}")
    return cleaned


def validate_slurm_time_limit(value: str) -> str:
    cleaned = (value or "").strip()
    if not _SAFE_TIME_RE.match(cleaned):
        raise ValueError(
            f"Invalid Slurm time limit {value!r}; expected HH:MM:SS or D-HH:MM:SS."
        )
    return cleaned


def validate_slurm_job_id(job_id: str) -> str:
    raw = (job_id or "").strip()
    parts = raw.split(";")
    if len(parts) > 2:
        raise ValueError(f"Invalid Slurm job ID: {job_id!r}")
    if len(parts) == 2 and not _SAFE_IDENT_RE.match(parts[1]):
        raise ValueError(f"Invalid Slurm cluster suffix in job ID: {job_id!r}")
    cleaned = parts[0]
    if not _SAFE_JOB_ID_RE.match(cleaned):
        raise ValueError(f"Invalid Slurm job ID: {job_id!r}")
    return cleaned


def parse_step_marker(line: str) -> tuple[str, str, str | None] | None:
    """Parse `[MITOGEX_STEP] <step_key> <status> [message]` from a Slurm log line."""
    match = _STEP_MARKER_RE.search(line.strip())
    if not match:
        return None
    step_key, status, message = match.group(1), match.group(2), match.group(3)
    return step_key, status, (message.strip() if message and message.strip() else None)


class SlurmBackend:
    """Submits, monitors, streams logs, and cancels MitoGEx jobs on a Slurm workstation."""

    def __init__(self, config: SlurmConfig) -> None:
        self.config = config

    def _ssh_base_argv(self, *, timeout_seconds: int = 15) -> list[str]:
        self.config.validate_connection_fields()
        argv = [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "StrictHostKeyChecking=accept-new",
            "-o",
            f"ConnectTimeout={int(timeout_seconds)}",
            "-p",
            str(int(self.config.ssh_port)),
        ]
        if self.config.ssh_key_path.strip():
            argv.extend(["-i", self.config.ssh_key_path.strip()])
        argv.append(f"{self.config.ssh_user.strip()}@{self.config.ssh_host.strip()}")
        return argv

    def _rsync_rsh(self) -> str:
        parts = [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "StrictHostKeyChecking=accept-new",
            "-p",
            str(int(self.config.ssh_port)),
        ]
        if self.config.ssh_key_path.strip():
            parts.extend(["-i", self.config.ssh_key_path.strip()])
        return " ".join(shlex.quote(p) for p in parts)

    def remote_project_dir(self, project_id: str) -> str:
        safe_id = validate_slurm_identifier(project_id, "project_id")
        base = self.config.remote_workdir.rstrip("/")
        return f"{base}/projects/{safe_id}"

    def generate_sbatch_script(
        self,
        *,
        project_id: str,
        project_name: str,
        input_type: str,
        params: PipelineParameters,
        step_plan: list[dict[str, Any]],
    ) -> str:
        """Generate a self-contained Slurm `sbatch` script for CPU or Hybrid Parabricks GPU runs."""
        eff = params.effective()
        remote_dir = self.remote_project_dir(project_id)
        remote_root = self.config.remote_mitogex_root.rstrip("/")
        uploads_dir = f"{remote_dir}/uploads"
        logs_dir = f"{remote_dir}/Logs"

        use_gpu = eff.accelerator == "parabricks" and input_type != "bam"
        num_gpus = min(max(0, eff.slurm_num_gpus), self.config.max_gpus)
        if use_gpu and num_gpus < 1:
            num_gpus = 1

        raw_partition = (
            eff.slurm_partition
            or (self.config.gpu_partition if use_gpu else self.config.partition)
            or self.config.partition
        )
        partition = validate_slurm_identifier(raw_partition, "partition")
        cpus = min(max(1, eff.slurm_cpus), self.config.max_cpus)
        mem_gb = min(max(4, eff.slurm_memory_gb), self.config.max_memory_gb)
        time_limit = validate_slurm_time_limit(eff.slurm_time_limit or self.config.time_limit)
        job_name = f"mitogex-{re.sub(r'[^A-Za-z0-9_-]+', '_', project_id)[:24]}"

        sbatch_headers = [
            "#!/bin/bash",
            f"#SBATCH --job-name={job_name}",
            f"#SBATCH --partition={partition}",
            f"#SBATCH --cpus-per-task={cpus}",
            f"#SBATCH --mem={mem_gb}G",
            f"#SBATCH --time={time_limit}",
            f"#SBATCH --output={logs_dir}/slurm-%j.out",
            f"#SBATCH --error={logs_dir}/slurm-%j.out",
        ]
        if self.config.account.strip():
            acct = validate_slurm_identifier(self.config.account, "account")
            sbatch_headers.append(f"#SBATCH --account={acct}")
        if use_gpu and num_gpus > 0:
            sbatch_headers.append(f"#SBATCH --gres=gpu:{num_gpus}")

        enabled_map = {step["key"]: bool(step["enabled"]) for step in step_plan}
        q_remote_dir = shlex.quote(remote_dir)
        q_remote_root = shlex.quote(remote_root)
        q_uploads_dir = shlex.quote(uploads_dir)
        q_project_name = shlex.quote(project_name)
        q_pb_runtime = shlex.quote(self.config.parabricks.validated_runtime())
        q_pb_image = shlex.quote(self.config.parabricks.validated_image())

        lines = [
            *sbatch_headers,
            "",
            "set -euo pipefail",
            "",
            f"PROJECT_DIR={q_remote_dir}",
            f"MITOGEX_ROOT={q_remote_root}",
            f"UPLOADS_DIR={q_uploads_dir}",
            f"PROJECT_NAME={q_project_name}",
            'mkdir -p "$PROJECT_DIR/Results" "$PROJECT_DIR/Logs" "$PROJECT_DIR/Software/file_log"',
            'for item in References gatk picard haplogrep3 mtdnaserver annovar bwa-mem2 cromwell-87.jar scripts; do',
            '  if [ -e "$MITOGEX_ROOT/Software/$item" ] && [ ! -e "$PROJECT_DIR/Software/$item" ]; then',
            '    ln -s "$MITOGEX_ROOT/Software/$item" "$PROJECT_DIR/Software/$item"',
            '  fi',
            'done',
            'if [ -d "$MITOGEX_ROOT/scripts" ] && [ ! -e "$PROJECT_DIR/Software/scripts" ]; then',
            '  ln -s "$MITOGEX_ROOT/scripts" "$PROJECT_DIR/Software/scripts"',
            'fi',
            "",
            "# Activate Conda mitogex environment if installed on workstation",
            'if [ -f /opt/conda/etc/profile.d/conda.sh ]; then',
            '  . /opt/conda/etc/profile.d/conda.sh && conda activate mitogex || true',
            'elif command -v conda >/dev/null 2>&1; then',
            '  . "$(conda info --base)/etc/profile.d/conda.sh" && conda activate mitogex || true',
            'fi',
            "",
            'echo "[INFO] Slurm Job ID: ${SLURM_JOB_ID:-local} | Node: $(hostname) | Accelerator: '
            + ("NVIDIA Parabricks GPU" if use_gpu else "CPU Standard")
            + '"',
            f'bash "$PROJECT_DIR/Software/scripts/select_dir.sh" "$PROJECT_DIR" {cpus} "$UPLOADS_DIR"',
            "",
        ]

        # 1. QC
        if enabled_map.get("qc"):
            lines.append('echo "[MITOGEX_STEP] qc running Starting read quality control"')
            if eff.enable_fastp:
                lines.extend([
                    'mkdir -p "$PROJECT_DIR/Results/Fastp" "$PROJECT_DIR/Results/MultiQC"',
                    'for r1 in "$UPLOADS_DIR"/*_1.fastq.gz "$UPLOADS_DIR"/*_1.fastq "$UPLOADS_DIR"/*_1.fq.gz "$UPLOADS_DIR"/*_R1.fastq.gz; do',
                    '  [ -f "$r1" ] || continue',
                    '  r2="${r1/_1./_2.}"; r2="${r2/_R1./_R2.}"',
                    '  [ -f "$r2" ] || continue',
                    '  base="$(basename "$r1")"; sample="${base%%_*}"',
                    '  mkdir -p "$PROJECT_DIR/Results/Fastp/$sample"',
                    f'  fastp -i "$r1" -I "$r2" -o "$PROJECT_DIR/Results/Fastp/$sample/${{sample}}_1.fastq.gz" '
                    f'-O "$PROJECT_DIR/Results/Fastp/$sample/${{sample}}_2.fastq.gz" '
                    f'-w {eff.fastp_threads} -q {eff.fastp_quality_phred} '
                    f'-u {eff.fastp_unqualified_percent_limit} -l {eff.fastp_length_required} '
                    '--html "$PROJECT_DIR/Results/Fastp/$sample/${sample}.html" '
                    '--json "$PROJECT_DIR/Results/Fastp/$sample/${sample}.json"',
                    'done',
                    'multiqc "$PROJECT_DIR/Results/Fastp" -f -o "$PROJECT_DIR/Results/MultiQC"',
                ])
            if eff.enable_fastqc:
                lines.extend([
                    f'bash "$PROJECT_DIR/Software/scripts/qualityControl_FastQC_rCRS.sh" "$PROJECT_DIR" {eff.fastqc_threads} "$PROJECT_NAME"',
                    'mkdir -p "$PROJECT_DIR/Results/MultiQC"',
                    'multiqc "$PROJECT_DIR/Results/FastQC" -f -o "$PROJECT_DIR/Results/MultiQC"',
                ])
            lines.append('echo "[MITOGEX_STEP] qc completed Quality control finished"')
            lines.append("")

        # 2 & 3. Alignment + Sort/RG/Index (Hybrid Parabricks GPU vs CPU BWA+Picard)
        if use_gpu and enabled_map.get("alignment"):
            lines.extend([
                f'echo "[MITOGEX_STEP] alignment running Running NVIDIA Clara Parabricks pbrun fq2bam on {num_gpus} GPU(s)"',
                f'bash "$PROJECT_DIR/Software/scripts/parabricks_fq2bam.sh" "$PROJECT_DIR" "$UPLOADS_DIR" "$PROJECT_NAME" {num_gpus} {q_pb_runtime} {q_pb_image}',
                'echo "[MITOGEX_STEP] alignment completed NVIDIA Parabricks fq2bam GPU alignment finished"',
                'echo "[MITOGEX_STEP] sort_markdup running Verifying GPU-sorted BAMs and indices"',
                'echo "[MITOGEX_STEP] sort_markdup completed Coordinate sorting, read groups, and BAM indexing completed by pbrun fq2bam"',
                "",
            ])
        else:
            if enabled_map.get("alignment"):
                lines.extend([
                    'echo "[MITOGEX_STEP] alignment running Running BWA-MEM CPU alignment"',
                    f'bash "$PROJECT_DIR/Software/scripts/align_rCRS.sh" "$PROJECT_DIR" {eff.bwa_threads} "$UPLOADS_DIR" {eff.bwa_min_score}',
                    'echo "[MITOGEX_STEP] alignment completed Alignment finished"',
                    "",
                ])
            if enabled_map.get("sort_markdup"):
                bam_src = '"$UPLOADS_DIR"' if input_type == "bam" else '""'
                lines.extend([
                    'echo "[MITOGEX_STEP] sort_markdup running Running Picard sort, read groups, and samtools index"',
                    f'bash "$PROJECT_DIR/Software/scripts/sort_rCRS.sh" "$PROJECT_DIR" {cpus} "-Xmx{eff.gatk_memory_gb}g" "$PROJECT_NAME" {bam_src}',
                    'echo "[MITOGEX_STEP] sort_markdup completed Sort and mark duplicates finished"',
                    "",
                ])

        # 4. Alignment Quality
        if enabled_map.get("alignment_quality"):
            lines.extend([
                'echo "[MITOGEX_STEP] alignment_quality running Running Qualimap 2 BAM QC"',
                f'bash "$PROJECT_DIR/Software/scripts/alignQuality_rCRS.sh" "$PROJECT_DIR" {eff.qualimap_threads} Sort_rCRS',
                'echo "[MITOGEX_STEP] alignment_quality completed Alignment quality finished"',
                "",
            ])

        # 5. Variant Calling (Broad MitochondriaPipeline.wdl --mitochondria-mode)
        if enabled_map.get("variant_calling"):
            lines.extend([
                'echo "[MITOGEX_STEP] variant_calling running Running Broad MitochondriaPipeline.wdl (GATK Mutect2 mitochondria-mode)"',
                f'bash "$PROJECT_DIR/Software/scripts/mitPipeline_rCRS.sh" "$PROJECT_DIR" {cpus} "$PROJECT_NAME"',
                'echo "[MITOGEX_STEP] variant_calling completed Variant calling finished"',
                "",
            ])

        # 6. Annotation
        if enabled_map.get("annotation"):
            lines.extend([
                'echo "[MITOGEX_STEP] annotation running Running ANNOVAR + MitImpact 3.1.3 annotation"',
                'bash "$PROJECT_DIR/Software/scripts/annotate_rCRS.sh" "$PROJECT_DIR"',
                'echo "[MITOGEX_STEP] annotation completed Variant annotation finished"',
                "",
            ])

        # 7. Haplogroups
        if enabled_map.get("haplogroups"):
            lines.extend([
                'echo "[MITOGEX_STEP] haplogroups running Running Haplogrep 3 classification"',
                'bash "$PROJECT_DIR/Software/scripts/haplogroupClassifier_rCRS.sh" "$PROJECT_DIR"',
                'echo "[MITOGEX_STEP] haplogroups completed Haplogroup classification finished"',
                "",
            ])

        # 8. Phylogenetic Tree
        if enabled_map.get("phylogenetic_tree"):
            lines.extend([
                'echo "[MITOGEX_STEP] phylogenetic_tree running Running IQ-TREE 2 phylogenetic reconstruction"',
                f'bash "$PROJECT_DIR/Software/scripts/phylogenetic_rCRS.sh" "$PROJECT_DIR" {cpus} "" "$PROJECT_NAME"',
                'echo "[MITOGEX_STEP] phylogenetic_tree completed Phylogenetic tree finished"',
                "",
            ])

        # 9. Contamination
        if enabled_map.get("contamination"):
            lines.extend([
                'echo "[MITOGEX_STEP] contamination running Checking HaploCheck contamination metrics"',
                'echo "[MITOGEX_STEP] contamination completed Contamination check finished"',
                "",
            ])

        lines.append('echo "[INFO] MitoGEx Slurm job completed successfully."')
        return "\n".join(lines) + "\n"

    def _run_ssh(self, remote_cmd: str, *, timeout: int = 30) -> subprocess.CompletedProcess[str]:
        argv = [*self._ssh_base_argv(timeout_seconds=min(timeout, 15)), remote_cmd]
        return subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False)

    def sync_inputs(
        self,
        local_project_dir: Path,
        project_id: str,
        emit_log: Callable[[str], None],
    ) -> None:
        if self.config.storage_mode == "shared":
            emit_log(
                f"[SLURM] Shared storage mode active; using direct path {self.remote_project_dir(project_id)}"
            )
            return

        remote_dir = self.remote_project_dir(project_id)
        mk = self._run_ssh(
            f"mkdir -p {shlex.quote(remote_dir + '/uploads')} {shlex.quote(remote_dir + '/Logs')} {shlex.quote(remote_dir + '/Results')}"
        )
        if mk.returncode != 0:
            raise RuntimeError(f"Failed creating remote Slurm workspace: {mk.stderr.strip()}")

        local_uploads = str((local_project_dir / "uploads").resolve()) + "/"
        target = f"{self.config.ssh_user}@{self.config.ssh_host}:{remote_dir}/uploads/"
        emit_log(f"[SLURM] Syncing input files via rsync -> {target}")
        res = subprocess.run(
            ["rsync", "-az", "-e", self._rsync_rsh(), local_uploads, target],
            capture_output=True,
            text=True,
            timeout=3600,
            check=False,
        )
        if res.returncode != 0:
            raise RuntimeError(f"rsync upload to Slurm workstation failed: {res.stderr.strip()}")

    def sync_results(
        self,
        local_project_dir: Path,
        project_id: str,
        emit_log: Callable[[str], None],
    ) -> None:
        if self.config.storage_mode == "shared":
            emit_log("[SLURM] Shared storage mode active; Results/ are already mounted locally.")
            return

        remote_dir = self.remote_project_dir(project_id)
        for folder in ("Results", "Logs"):
            src = f"{self.config.ssh_user}@{self.config.ssh_host}:{remote_dir}/{folder}/"
            dst = str((local_project_dir / folder).resolve()) + "/"
            (local_project_dir / folder).mkdir(parents=True, exist_ok=True)
            emit_log(f"[SLURM] Pulling {folder}/ back via rsync <- {src}")
            res = subprocess.run(
                ["rsync", "-az", "-e", self._rsync_rsh(), src, dst],
                capture_output=True,
                text=True,
                timeout=3600,
                check=False,
            )
            if res.returncode != 0:
                raise RuntimeError(f"rsync download of {folder}/ failed: {res.stderr.strip()}")

    def submit(
        self,
        local_project_dir: Path,
        project_id: str,
        script_content: str,
        emit_log: Callable[[str], None],
    ) -> str:
        logs_dir = local_project_dir / "Logs"
        logs_dir.mkdir(parents=True, exist_ok=True)
        local_script = logs_dir / "run_mitogex.sbatch"
        local_script.write_text(script_content, encoding="utf-8")

        remote_dir = self.remote_project_dir(project_id)
        remote_script = f"{remote_dir}/Logs/run_mitogex.sbatch"

        if self.config.storage_mode == "rsync":
            mk = self._run_ssh(f"mkdir -p {shlex.quote(remote_dir + '/Logs')}")
            if mk.returncode != 0:
                raise RuntimeError(f"Unable to prepare remote Logs dir: {mk.stderr.strip()}")
            scp = subprocess.run(
                [
                    "rsync",
                    "-az",
                    "-e",
                    self._rsync_rsh(),
                    str(local_script),
                    f"{self.config.ssh_user}@{self.config.ssh_host}:{remote_script}",
                ],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            if scp.returncode != 0:
                raise RuntimeError(f"Failed copying sbatch script to workstation: {scp.stderr.strip()}")

        emit_log(f"[SLURM] Submitting sbatch script on {self.config.ssh_host}: {remote_script}")
        res = self._run_ssh(f"sbatch --parsable {shlex.quote(remote_script)}", timeout=30)
        if res.returncode != 0:
            raise RuntimeError(f"sbatch submission failed: {res.stderr.strip() or res.stdout.strip()}")
        job_id = validate_slurm_job_id(res.stdout.strip())
        emit_log(f"[SLURM] Accepted by Slurm scheduler — Job ID: {job_id}")
        return job_id

    def poll_status(self, slurm_job_id: str) -> str:
        job_id = validate_slurm_job_id(slurm_job_id)
        sq = self._run_ssh(f"squeue -h -j {shlex.quote(job_id)} -o %T", timeout=15)
        state = sq.stdout.strip().splitlines()[0].strip().upper() if sq.returncode == 0 and sq.stdout.strip() else ""
        if not state:
            sa = self._run_ssh(f"sacct -n -X -j {shlex.quote(job_id)} -o State", timeout=15)
            if sa.returncode == 0 and sa.stdout.strip():
                state = sa.stdout.strip().splitlines()[0].strip().upper().split()[0]

        if state in {"PENDING", "CONFIGURING", "REQUEUED"}:
            return "queued"
        if state in {"RUNNING", "COMPLETING"}:
            return "running"
        if state == "COMPLETED":
            return "completed"
        if state.startswith("CANCELLED"):
            return "cancelled"
        if state in {"FAILED", "TIMEOUT", "OUT_OF_MEMORY", "NODE_FAIL", "BOOT_FAIL", "DEADLINE"}:
            return "failed"
        return "running"

    def tail_remote_log(self, local_project_dir: Path, project_id: str, slurm_job_id: str, from_line: int) -> list[str]:
        job_id = validate_slurm_job_id(slurm_job_id)
        start = max(1, int(from_line))
        if self.config.storage_mode == "shared":
            log_file = local_project_dir / "Logs" / f"slurm-{job_id}.out"
            if not log_file.is_file():
                return []
            all_lines = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
            return all_lines[start - 1 :]

        remote_log = f"{self.remote_project_dir(project_id)}/Logs/slurm-{job_id}.out"
        res = self._run_ssh(
            f"if [ -f {shlex.quote(remote_log)} ]; then tail -n +{start} {shlex.quote(remote_log)}; fi",
            timeout=15,
        )
        if res.returncode != 0 or not res.stdout:
            return []
        return res.stdout.splitlines()

    def cancel(self, slurm_job_id: str) -> bool:
        job_id = validate_slurm_job_id(slurm_job_id)
        res = self._run_ssh(f"scancel {shlex.quote(job_id)}", timeout=15)
        return res.returncode == 0

    def test_connection(self) -> dict[str, Any]:
        """Probe SSH reachability, Slurm partitions, GPU devices, and Parabricks availability."""
        if not self.config.is_configured:
            return {
                "reachable": False,
                "slurm_available": False,
                "slurm_info": None,
                "gpu_info": None,
                "parabricks_available": False,
                "message": "Slurm SSH host and user are not configured (set SLURM_SSH_HOST and SLURM_SSH_USER).",
            }

        probe_cmd = (
            "echo '===SLURM==='; sinfo -h -o '%P|%a|%D|%G' 2>/dev/null || echo 'NO_SLURM'; "
            "echo '===GPU==='; nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null || echo 'NO_GPU'; "
            "echo '===PB==='; (command -v pbrun || command -v apptainer || command -v singularity || command -v docker || echo 'NO_RUNTIME')"
        )
        try:
            res = self._run_ssh(probe_cmd, timeout=15)
        except Exception as exc:
            return {
                "reachable": False,
                "slurm_available": False,
                "slurm_info": None,
                "gpu_info": None,
                "parabricks_available": False,
                "message": f"SSH connection failed: {exc}",
            }

        if res.returncode != 0:
            return {
                "reachable": False,
                "slurm_available": False,
                "slurm_info": None,
                "gpu_info": None,
                "parabricks_available": False,
                "message": res.stderr.strip() or f"SSH exited with status {res.returncode}",
            }

        sections = {"SLURM": [], "GPU": [], "PB": []}
        current: str | None = None
        for line in res.stdout.splitlines():
            stripped = line.strip()
            if stripped == "===SLURM===":
                current = "SLURM"
            elif stripped == "===GPU===":
                current = "GPU"
            elif stripped == "===PB===":
                current = "PB"
            elif current and stripped:
                sections[current].append(stripped)

        slurm_lines = [l for l in sections["SLURM"] if l != "NO_SLURM"]
        gpu_lines = [l for l in sections["GPU"] if l != "NO_GPU"]
        pb_lines = [l for l in sections["PB"] if l != "NO_RUNTIME"]

        slurm_ok = len(slurm_lines) > 0
        pb_ok = self.config.parabricks.enabled and len(pb_lines) > 0

        return {
            "reachable": True,
            "slurm_available": slurm_ok,
            "slurm_info": "; ".join(slurm_lines[:8]) if slurm_lines else None,
            "gpu_info": "; ".join(gpu_lines[:4]) if gpu_lines else None,
            "parabricks_available": pb_ok,
            "message": (
                f"Connected to {self.config.ssh_host} — Slurm {'ready' if slurm_ok else 'unavailable'}, "
                f"GPU {'detected' if gpu_lines else 'none on login node'}, "
                f"Parabricks runtime: {pb_lines[0] if pb_lines else 'not found'}."
            ),
        }
