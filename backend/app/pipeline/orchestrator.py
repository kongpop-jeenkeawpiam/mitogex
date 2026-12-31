"""Pipeline orchestrator supporting both real bioinformatics execution and realistic mock mode."""

from __future__ import annotations

import re
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from app.pipeline.definitions import PipelineParameters, resolve_steps
from app.pipeline.mock_data import DEFAULT_DEMO_SAMPLES, generate_demo_results
from app.pipeline.parabricks import ParabricksConfig, build_fq2bam_command
from app.pipeline.slurm_backend import SlurmBackend, SlurmConfig, parse_step_marker
from app.pipeline.workspace import WorkspaceManager

StepCallback = Callable[[str, str, str | None], None]
LogCallback = Callable[[str], None]
CancelCheck = Callable[[], bool]
SlurmJobIdCallback = Callable[[str], None]

_FASTQ_SUFFIX_RE = re.compile(
    r"(?:_R?[12](?:_001)?)?\.(?:fastq|fq)(?:\.gz)?$",
    re.IGNORECASE,
)
_BAM_SUFFIX_RE = re.compile(r"(?:\.sort(?:\.realigned)?)?\.bam$", re.IGNORECASE)


class PipelineCancelledError(Exception):
    """Raised internally when a running pipeline is cancelled by the user."""


def detect_samples_from_uploads(uploads_dir: Path) -> tuple[list[str], str]:
    """Inspect an uploads directory and infer deduplicated sample names and input type."""
    uploads_dir = Path(uploads_dir)
    if not uploads_dir.is_dir():
        return [], "fastq"

    fastq_samples: set[str] = set()
    bam_samples: set[str] = set()

    for path in sorted(uploads_dir.iterdir()):
        if not path.is_file():
            continue
        name = path.name
        lower = name.lower()
        if lower.endswith((".fastq.gz", ".fastq", ".fq.gz", ".fq")):
            sample = _FASTQ_SUFFIX_RE.sub("", name).strip("._-")
            if sample:
                fastq_samples.add(sample)
        elif lower.endswith(".bam"):
            sample = _BAM_SUFFIX_RE.sub("", name).strip("._-")
            if sample:
                bam_samples.add(sample)

    if bam_samples and not fastq_samples:
        return sorted(bam_samples), "bam"
    if fastq_samples:
        return sorted(fastq_samples), "fastq"
    return [], "fastq"


def _find_fastq_pairs(uploads_dir: Path) -> list[tuple[str, Path, Path]]:
    """Pair R1 and R2 FASTQ files in `uploads_dir` deterministically."""
    pairs: list[tuple[str, Path, Path]] = []
    if not uploads_dir.is_dir():
        return pairs

    r1_patterns = (
        ("_1.fastq.gz", "_2.fastq.gz"),
        ("_1.fastq", "_2.fastq"),
        ("_1.fq.gz", "_2.fq.gz"),
        ("_1.fq", "_2.fq"),
        ("_R1.fastq.gz", "_R2.fastq.gz"),
        ("_R1.fastq", "_R2.fastq"),
        ("_R1_001.fastq.gz", "_R2_001.fastq.gz"),
    )

    seen: set[str] = set()
    for path in sorted(uploads_dir.iterdir()):
        if not path.is_file():
            continue
        for r1_ext, r2_ext in r1_patterns:
            if path.name.endswith(r1_ext):
                sample = path.name[: -len(r1_ext)]
                r2_path = path.with_name(f"{sample}{r2_ext}")
                if r2_path.is_file() and sample not in seen:
                    seen.add(sample)
                    pairs.append((sample, path, r2_path))
                break
    return pairs


class PipelineOrchestrator:
    """Executes the 9-stage MitoGEx mitochondrial analysis pipeline in `mock` or `real` mode."""

    def __init__(
        self,
        workspace_manager: WorkspaceManager,
        mode: str = "mock",
        *,
        step_delay_seconds: float = 0.05,
        slurm_config: SlurmConfig | None = None,
        parabricks_config: ParabricksConfig | None = None,
    ) -> None:
        normalized_mode = (mode or "mock").strip().lower()
        if normalized_mode not in {"mock", "real"}:
            raise ValueError(f"Unsupported pipeline mode: {mode!r} (expected 'mock' or 'real')")
        self.workspace_manager = workspace_manager
        self.mode = normalized_mode
        self.step_delay_seconds = max(0.0, float(step_delay_seconds))
        self.slurm_config = slurm_config or SlurmConfig(local_data_root=workspace_manager.data_root)
        self.parabricks_config = parabricks_config or self.slurm_config.parabricks
        self._cancel_lock = threading.Lock()
        self._cancel_events: dict[str, threading.Event] = {}

    def request_cancel(self, project_id: str) -> None:
        """Signal an in-flight run for `project_id` to stop cleanly."""
        with self._cancel_lock:
            ev = self._cancel_events.setdefault(project_id, threading.Event())
            ev.set()

    def _clear_cancel(self, project_id: str) -> threading.Event:
        with self._cancel_lock:
            ev = threading.Event()
            self._cancel_events[project_id] = ev
            return ev

    @staticmethod
    def _should_cancel(
        cancel_event: threading.Event,
        is_cancelled: CancelCheck | None,
    ) -> bool:
        if cancel_event.is_set():
            return True
        if is_cancelled is not None:
            try:
                return bool(is_cancelled())
            except Exception:
                return False
        return False

    def run_project(
        self,
        project_id: str,
        project_name: str,
        input_type: str,
        params: PipelineParameters,
        on_step_update: StepCallback,
        on_log: LogCallback,
        *,
        is_cancelled: CancelCheck | None = None,
        samples: list[str] | None = None,
        on_slurm_job_id: SlurmJobIdCallback | None = None,
    ) -> dict[str, Any]:
        """Execute all enabled stages for a project, streaming logs and updating step states."""
        cancel_event = self._clear_cancel(project_id)
        project_dir = self.workspace_manager.prepare_job_workspace(project_id)
        uploads_dir = self.workspace_manager.get_uploads_dir(project_id)
        results_dir = self.workspace_manager.get_results_dir(project_id)
        logs_dir = self.workspace_manager.get_logs_dir(project_id)
        log_file_path = logs_dir / "pipeline.log"

        detected_samples, detected_type = detect_samples_from_uploads(uploads_dir)
        active_samples = [s for s in (samples or detected_samples) if s]
        if not active_samples and self.mode == "mock":
            active_samples = list(DEFAULT_DEMO_SAMPLES)

        resolved_input = (input_type or "auto").strip().lower()
        if resolved_input == "auto":
            resolved_input = detected_type

        eff_params = params.effective()
        step_plan = resolve_steps(eff_params, resolved_input, len(active_samples))

        step_statuses: dict[str, str] = {}

        with log_file_path.open("w", encoding="utf-8") as log_handle:

            def emit_log(message: str) -> None:
                stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
                formatted = f"[{stamp}] {message}"
                log_handle.write(formatted + "\n")
                log_handle.flush()
                on_log(formatted)

            emit_log(
                f"[INFO] Starting MitoGEx pipeline ({self.mode} mode) for '{project_name}' "
                f"[project={project_id}, input_type={resolved_input}, samples={len(active_samples)}, "
                f"backend={eff_params.compute_backend}, accelerator={eff_params.accelerator}]"
            )
            emit_log(f"[INFO] Reference genome: GRCh38 (rCRS, 16,569 bp)")
            if active_samples:
                emit_log(f"[INFO] Samples: {', '.join(active_samples)}")

            slurm_job_id: str | None = None
            if self.mode == "mock" and eff_params.compute_backend == "slurm":
                slurm_job_id = str(abs(hash(f"{project_id}-{time.time()}")) % 900000 + 100000)
                if on_slurm_job_id is not None:
                    on_slurm_job_id(slurm_job_id)
                part = (
                    eff_params.slurm_partition
                    or (
                        self.slurm_config.gpu_partition
                        if eff_params.accelerator == "parabricks"
                        else self.slurm_config.partition
                    )
                )
                gres_note = (
                    f" --gres=gpu:{max(1, eff_params.slurm_num_gpus)}"
                    if eff_params.accelerator == "parabricks" and resolved_input != "bam"
                    else ""
                )
                emit_log(
                    f"[SLURM] Simulated workstation submission (Job ID: {slurm_job_id}, "
                    f"partition={part}, cpus={eff_params.slurm_cpus}, mem={eff_params.slurm_memory_gb}G{gres_note})"
                )

            # Notify skipped steps up front
            for step in step_plan:
                if not step["enabled"]:
                    step_statuses[step["key"]] = "skipped"
                    on_step_update(step["key"], "skipped", step["skip_reason"])
                    emit_log(f"[SKIP] {step['label']}: {step['skip_reason']}")

            enabled_steps = [step for step in step_plan if step["enabled"]]
            enabled_keys = {step["key"] for step in enabled_steps}

            try:
                if self.mode == "real" and eff_params.compute_backend == "slurm":
                    slurm_job_id = self._run_via_slurm(
                        project_id=project_id,
                        project_dir=project_dir,
                        project_name=project_name,
                        input_type=resolved_input,
                        params=eff_params,
                        step_plan=step_plan,
                        step_statuses=step_statuses,
                        on_step_update=on_step_update,
                        on_slurm_job_id=on_slurm_job_id,
                        emit_log=emit_log,
                        cancel_event=cancel_event,
                        is_cancelled=is_cancelled,
                    )
                else:
                    for step in enabled_steps:
                        step_key = step["key"]
                        if self._should_cancel(cancel_event, is_cancelled):
                            raise PipelineCancelledError("Pipeline cancelled before starting step.")

                        step_statuses[step_key] = "running"
                        on_step_update(step_key, "running", step.get("notice"))
                        emit_log(f"[STEP] Starting {step['order']}/9: {step['label']} ({step['tool']})")

                        if self.mode == "mock":
                            self._run_mock_step(
                                step_key=step_key,
                                project_name=project_name,
                                samples=active_samples,
                                params=eff_params,
                                emit_log=emit_log,
                                cancel_event=cancel_event,
                                is_cancelled=is_cancelled,
                            )
                        else:
                            self._run_real_step(
                                step_key=step_key,
                                project_dir=project_dir,
                                uploads_dir=uploads_dir,
                                results_dir=results_dir,
                                project_name=project_name,
                                input_type=resolved_input,
                                samples=active_samples,
                                params=eff_params,
                                emit_log=emit_log,
                                cancel_event=cancel_event,
                                is_cancelled=is_cancelled,
                            )

                        step_statuses[step_key] = "completed"
                        on_step_update(step_key, "completed", step.get("notice"))
                        emit_log(f"[DONE] Completed {step['label']}")

                if self.mode == "mock":
                    if eff_params.enable_fastp and eff_params.enable_fastqc:
                        qc_tool_mode = "both"
                    elif eff_params.enable_fastqc:
                        qc_tool_mode = "fastqc"
                    else:
                        qc_tool_mode = "fastp"

                    generate_demo_results(
                        results_dir=results_dir,
                        logs_dir=logs_dir,
                        project_name=project_name,
                        samples=active_samples,
                        input_type=resolved_input,
                        enabled_steps=enabled_keys,
                        qc_tool=qc_tool_mode,
                        write_log=False,
                    )
                    emit_log(
                        f"[INFO] Materialized results under {results_dir} "
                        f"for {len(active_samples)} sample(s)."
                    )

                emit_log("[INFO] MitoGEx pipeline finished successfully.")
                return {
                    "status": "completed",
                    "project_id": project_id,
                    "mode": self.mode,
                    "compute_backend": eff_params.compute_backend,
                    "accelerator": eff_params.accelerator,
                    "slurm_job_id": slurm_job_id,
                    "input_type": resolved_input,
                    "sample_count": len(active_samples),
                    "samples": active_samples,
                    "steps": step_statuses,
                    "error": None,
                }

            except PipelineCancelledError as exc:
                emit_log(f"[WARN] {exc}")
                for step in enabled_steps:
                    key = step["key"]
                    if step_statuses.get(key) not in {"completed", "skipped", "failed"}:
                        step_statuses[key] = "cancelled"
                        on_step_update(key, "cancelled", "Cancelled by user.")
                return {
                    "status": "cancelled",
                    "project_id": project_id,
                    "mode": self.mode,
                    "input_type": resolved_input,
                    "sample_count": len(active_samples),
                    "samples": active_samples,
                    "steps": step_statuses,
                    "error": str(exc),
                }

            except Exception as exc:
                emit_log(f"[ERROR] Pipeline step failed: {exc}")
                failed_key = next(
                    (k for k, st in step_statuses.items() if st == "running"),
                    None,
                )
                if failed_key:
                    step_statuses[failed_key] = "failed"
                    on_step_update(failed_key, "failed", str(exc))
                return {
                    "status": "failed",
                    "project_id": project_id,
                    "mode": self.mode,
                    "input_type": resolved_input,
                    "sample_count": len(active_samples),
                    "samples": active_samples,
                    "steps": step_statuses,
                    "error": str(exc),
                }

    def _sleep_or_cancel(
        self,
        seconds: float,
        cancel_event: threading.Event,
        is_cancelled: CancelCheck | None,
    ) -> None:
        if seconds <= 0:
            if self._should_cancel(cancel_event, is_cancelled):
                raise PipelineCancelledError("Pipeline run cancelled by user.")
            return
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if self._should_cancel(cancel_event, is_cancelled):
                raise PipelineCancelledError("Pipeline run cancelled by user.")
            time.sleep(min(0.02, max(0.0, deadline - time.monotonic())))

    def _run_mock_step(
        self,
        *,
        step_key: str,
        project_name: str,
        samples: list[str],
        params: PipelineParameters,
        emit_log: Callable[[str], None],
        cancel_event: threading.Event,
        is_cancelled: CancelCheck | None,
    ) -> None:
        sample_preview = ", ".join(samples[:6]) + ("..." if len(samples) > 6 else "")
        commands: dict[str, list[str]] = {
            "qc": [
                (
                    f"[CMD] fastp -w {params.fastp_threads} -q {params.fastp_quality_phred} "
                    f"-u {params.fastp_unqualified_percent_limit} -l {params.fastp_length_required} "
                    f"({len(samples)} paired FASTQ sample(s))"
                    if params.enable_fastp
                    else f"[CMD] fastqc -t {params.fastqc_threads} ({len(samples)} sample(s))"
                ),
                "[CMD] multiqc Results/ -f -o Results/MultiQC/",
            ],
            "alignment": (
                [
                    f"[CMD] pbrun fq2bam --num-gpus {max(1, params.slurm_num_gpus)} --ref Homo_sapiens_assembly38.fasta [{sample_preview}] (NVIDIA Clara Parabricks GPU)",
                    "[INFO] GPU-accelerated BWA-MEM + coordinate sort + read groups + BAM index -> Results/Sort_rCRS/",
                ]
                if params.accelerator == "parabricks"
                else [
                    f"[CMD] bwa mem -t {params.bwa_threads} -T {params.bwa_min_score} -M -P Homo_sapiens_assembly38.fasta [{sample_preview}]",
                    f"[CMD] samtools view -@{params.bwa_threads} -bS -> Results/BAM_rCRS/",
                ]
            ),
            "sort_markdup": (
                [
                    "[INFO] Coordinate sorting, read-group tagging, and BAM indexing already completed by NVIDIA Parabricks fq2bam.",
                ]
                if params.accelerator == "parabricks"
                else [
                    f"[CMD] java -Xmx{params.gatk_memory_gb}g -jar picard.jar AddOrReplaceReadGroups SORT_ORDER=coordinate RGID={project_name}",
                    f"[CMD] samtools index -@{params.threads} Results/Sort_rCRS/*.sort.bam",
                ]
            ),
            "alignment_quality": [
                f"[CMD] qualimap bamqc -nt {params.qualimap_threads} -outformat html ({len(samples)} sample(s))",
                (
                    "[CMD] qualimap multi-bamqc -d Results/AlignmentQuality/multi_sample_input.txt -outdir Results/MultiSample_QC/"
                    if len(samples) >= 2
                    else "[INFO] Skipping Multi-Sample BAM QC (requires >= 2 samples)."
                ),
            ],
            "variant_calling": [
                f"[CMD] java -Xmx{params.gatk_memory_gb}g -jar cromwell-87.jar run MitochondriaPipeline.wdl (GATK Mutect2 mitochondria mode)",
                "[INFO] Exported split VCFs to Results/Main_analysis_pipeline_output/VCF/",
            ],
            "annotation": [
                "[CMD] table_annovar.pl -buildver hg38 -protocol MitImpact313 -operation f -otherinfo",
                "[CMD] python extract_heteroplasmy.py *.hg38_multianno.txt -> *.hg38_multianno_clean.txt",
            ],
            "haplogroups": [
                "[CMD] haplogrep3 classify --tree=phylotree-fu-rcrs@1.2 --write-fasta --write-qc",
            ],
            "phylogenetic_tree": [
                f"[CMD] iqtree2 -s Results/Phylogenetic/{project_name}.fasta -m MFP -B 1000 -T AUTO",
            ],
            "contamination": [
                "[CMD] java -jar haplocheckCLI.jar -> Results/Main_analysis_pipeline_output/Statistics/*.contamination_metrics.txt",
            ],
        }

        for line in commands.get(step_key, [f"[INFO] Running {step_key}"]):
            emit_log(line)
            self._sleep_or_cancel(self.step_delay_seconds / 2, cancel_event, is_cancelled)

    def _exec_command(
        self,
        argv: list[str],
        *,
        cwd: Path,
        emit_log: Callable[[str], None],
        cancel_event: threading.Event,
        is_cancelled: CancelCheck | None,
    ) -> None:
        """Execute a subprocess safely using an argument list (NEVER shell=True) with live log streaming."""
        emit_log(f"[CMD] {' '.join(argv)}")
        proc = subprocess.Popen(
            argv,
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        assert proc.stdout is not None
        try:
            for line in proc.stdout:
                emit_log(line.rstrip("\r\n"))
                if self._should_cancel(cancel_event, is_cancelled):
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    raise PipelineCancelledError("Pipeline cancelled while subprocess was running.")
            rc = proc.wait()
            if rc != 0:
                raise RuntimeError(f"Command failed with exit code {rc}: {argv[0]}")
        finally:
            if proc.stdout:
                proc.stdout.close()

    def _resolve_script(self, project_dir: Path, script_name: str) -> Path:
        candidates = [
            project_dir / "Software" / "scripts" / script_name,
            self.workspace_manager.mitogex_root / "scripts" / script_name,
        ]
        for candidate in candidates:
            if candidate.is_file():
                return candidate
        raise FileNotFoundError(f"Required pipeline script not found: {script_name}")

    def _run_real_step(
        self,
        *,
        step_key: str,
        project_dir: Path,
        uploads_dir: Path,
        results_dir: Path,
        project_name: str,
        input_type: str,
        samples: list[str],
        params: PipelineParameters,
        emit_log: Callable[[str], None],
        cancel_event: threading.Event,
        is_cancelled: CancelCheck | None,
    ) -> None:
        # Ensure isolated Software/file_log/*.txt exists before running scripts
        select_script = self._resolve_script(project_dir, "select_dir.sh")
        file_log_marker = project_dir / "Software" / "file_log" / "all_file_log.txt"
        if not file_log_marker.is_file():
            self._exec_command(
                ["bash", str(select_script), str(project_dir), str(params.threads), str(uploads_dir)],
                cwd=project_dir,
                emit_log=emit_log,
                cancel_event=cancel_event,
                is_cancelled=is_cancelled,
            )

        if step_key == "qc":
            qc_multiqc_inputs: list[str] = []
            if params.enable_fastp:
                pairs = _find_fastq_pairs(uploads_dir)
                if not pairs:
                    raise RuntimeError("No paired FASTQ files found in project uploads directory for fastp.")
                for sample, r1, r2 in pairs:
                    out_dir = results_dir / "Fastp" / sample
                    out_dir.mkdir(parents=True, exist_ok=True)
                    self._exec_command(
                        [
                            "fastp",
                            "-i", str(r1),
                            "-I", str(r2),
                            "-o", str(out_dir / f"{sample}_1.fastq.gz"),
                            "-O", str(out_dir / f"{sample}_2.fastq.gz"),
                            "-w", str(params.fastp_threads),
                            "-q", str(params.fastp_quality_phred),
                            "-u", str(params.fastp_unqualified_percent_limit),
                            "-l", str(params.fastp_length_required),
                            "--html", str(out_dir / f"{sample}.html"),
                            "--json", str(out_dir / f"{sample}.json"),
                        ],
                        cwd=out_dir,
                        emit_log=emit_log,
                        cancel_event=cancel_event,
                        is_cancelled=is_cancelled,
                    )
                qc_multiqc_inputs.append(str(results_dir / "Fastp"))

            if params.enable_fastqc:
                fastqc_script = self._resolve_script(project_dir, "qualityControl_FastQC_rCRS.sh")
                self._exec_command(
                    ["bash", str(fastqc_script), str(project_dir), str(params.fastqc_threads), project_name],
                    cwd=project_dir,
                    emit_log=emit_log,
                    cancel_event=cancel_event,
                    is_cancelled=is_cancelled,
                )
                qc_multiqc_inputs.append(str(results_dir / "FastQC"))

            if qc_multiqc_inputs:
                multiqc_dir = results_dir / "MultiQC"
                multiqc_dir.mkdir(parents=True, exist_ok=True)
                self._exec_command(
                    ["multiqc", *qc_multiqc_inputs, "-f", "-o", str(multiqc_dir)],
                    cwd=project_dir,
                    emit_log=emit_log,
                    cancel_event=cancel_event,
                    is_cancelled=is_cancelled,
                )

        elif step_key == "alignment":
            if params.accelerator == "parabricks":
                if not self.parabricks_config.enabled:
                    raise RuntimeError(
                        "NVIDIA Parabricks GPU acceleration requested, but PARABRICKS_ENABLED is false."
                    )
                fastp_dir = results_dir / "Fastp"
                pairs = _find_fastq_pairs(uploads_dir)
                ref_fasta = project_dir / "Software" / "References" / "hg38" / "Homo_sapiens_assembly38.fasta"
                sort_dir = results_dir / "Sort_rCRS"
                sort_dir.mkdir(parents=True, exist_ok=True)
                for sample, r1, r2 in pairs:
                    fastp_r1 = fastp_dir / sample / f"{sample}_1.fastq.gz"
                    fastp_r2 = fastp_dir / sample / f"{sample}_2.fastq.gz"
                    in_r1 = fastp_r1 if fastp_r1.is_file() else r1
                    in_r2 = fastp_r2 if fastp_r2.is_file() else r2
                    out_bam = sort_dir / f"{sample}.sort.bam"
                    cmd = build_fq2bam_command(
                        self.parabricks_config,
                        ref_fasta=ref_fasta,
                        in_r1=in_r1,
                        in_r2=in_r2,
                        out_bam=out_bam,
                        sample_name=sample,
                        project_name=project_name,
                        mount_dirs=[project_dir.resolve(), uploads_dir.resolve(), ref_fasta.resolve().parent],
                        num_gpus=max(1, params.slurm_num_gpus),
                    )
                    self._exec_command(
                        cmd,
                        cwd=project_dir,
                        emit_log=emit_log,
                        cancel_event=cancel_event,
                        is_cancelled=is_cancelled,
                    )
                return

            align_script = self._resolve_script(project_dir, "align_rCRS.sh")
            self._exec_command(
                [
                    "bash",
                    str(align_script),
                    str(project_dir),
                    str(params.bwa_threads),
                    str(uploads_dir),
                    str(params.bwa_min_score),
                ],
                cwd=project_dir,
                emit_log=emit_log,
                cancel_event=cancel_event,
                is_cancelled=is_cancelled,
            )

        elif step_key == "sort_markdup":
            if params.accelerator == "parabricks" and input_type != "bam":
                emit_log(
                    "[INFO] Sorted BAMs and indices were produced by NVIDIA Parabricks fq2bam; skipping duplicate Picard sort."
                )
                return
            sort_script = self._resolve_script(project_dir, "sort_rCRS.sh")
            bam_source = str(uploads_dir) if input_type == "bam" else ""
            self._exec_command(
                [
                    "bash",
                    str(sort_script),
                    str(project_dir),
                    str(params.threads),
                    f"-Xmx{params.gatk_memory_gb}g",
                    project_name,
                    bam_source,
                ],
                cwd=project_dir,
                emit_log=emit_log,
                cancel_event=cancel_event,
                is_cancelled=is_cancelled,
            )

        elif step_key == "alignment_quality":
            aq_script = self._resolve_script(project_dir, "alignQuality_rCRS.sh")
            aligned_dir = results_dir / "Main_analysis_pipeline_output" / "Align"
            bam_subfolder = (
                "Main_analysis_pipeline_output/Align"
                if aligned_dir.is_dir() and any(aligned_dir.glob("*.bam"))
                else "Sort_rCRS"
            )
            self._exec_command(
                [
                    "bash",
                    str(aq_script),
                    str(project_dir),
                    str(params.qualimap_threads),
                    bam_subfolder,
                ],
                cwd=project_dir,
                emit_log=emit_log,
                cancel_event=cancel_event,
                is_cancelled=is_cancelled,
            )

        elif step_key == "variant_calling":
            mit_script = self._resolve_script(project_dir, "mitPipeline_rCRS.sh")
            self._exec_command(
                ["bash", str(mit_script), str(project_dir), str(params.threads), project_name],
                cwd=project_dir,
                emit_log=emit_log,
                cancel_event=cancel_event,
                is_cancelled=is_cancelled,
            )

        elif step_key == "annotation":
            ann_script = self._resolve_script(project_dir, "annotate_rCRS.sh")
            self._exec_command(
                ["bash", str(ann_script), str(project_dir)],
                cwd=project_dir,
                emit_log=emit_log,
                cancel_event=cancel_event,
                is_cancelled=is_cancelled,
            )

        elif step_key == "haplogroups":
            hap_script = self._resolve_script(project_dir, "haplogroupClassifier_rCRS.sh")
            self._exec_command(
                ["bash", str(hap_script), str(project_dir)],
                cwd=project_dir,
                emit_log=emit_log,
                cancel_event=cancel_event,
                is_cancelled=is_cancelled,
            )

        elif step_key == "phylogenetic_tree":
            phylo_script = self._resolve_script(project_dir, "phylogenetic_rCRS.sh")
            self._exec_command(
                [
                    "bash",
                    str(phylo_script),
                    str(project_dir),
                    str(params.threads),
                    "",
                    project_name,
                ],
                cwd=project_dir,
                emit_log=emit_log,
                cancel_event=cancel_event,
                is_cancelled=is_cancelled,
            )

        elif step_key == "contamination":
            stats_dir = results_dir / "Main_analysis_pipeline_output" / "Statistics"
            existing = list(stats_dir.glob("*.contamination_metrics.txt")) if stats_dir.is_dir() else []
            if existing:
                emit_log(
                    f"[INFO] HaploCheck contamination metrics already generated by Mutect2 WDL ({len(existing)} file(s))."
                )
                return
            jar = project_dir / "Software" / "mtdnaserver" / "haplocheckCLI.jar"
            vcf_dir = results_dir / "Main_analysis_pipeline_output" / "Haplogroup_check"
            if jar.is_file() and vcf_dir.is_dir():
                stats_dir.mkdir(parents=True, exist_ok=True)
                for vcf in sorted(vcf_dir.glob("*.vcf")):
                    sample = vcf.name.replace("_splitAndPassOnly.vcf", "")
                    out_file = stats_dir / f"{sample}.contamination_metrics.txt"
                    self._exec_command(
                        ["java", "-jar", str(jar), str(vcf), "--out", str(out_file)],
                        cwd=project_dir,
                        emit_log=emit_log,
                        cancel_event=cancel_event,
                        is_cancelled=is_cancelled,
                    )
            else:
                emit_log("[WARN] HaploCheck CLI jar or filtered VCFs unavailable; skipping standalone HaploCheck.")

    def _run_via_slurm(
        self,
        *,
        project_id: str,
        project_dir: Path,
        project_name: str,
        input_type: str,
        params: PipelineParameters,
        step_plan: list[dict[str, Any]],
        step_statuses: dict[str, str],
        on_step_update: StepCallback,
        on_slurm_job_id: SlurmJobIdCallback | None,
        emit_log: Callable[[str], None],
        cancel_event: threading.Event,
        is_cancelled: CancelCheck | None,
    ) -> str:
        if not self.slurm_config.is_configured:
            raise RuntimeError(
                "Slurm workstation backend selected, but SLURM_SSH_HOST / SLURM_SSH_USER are not configured."
            )
        if params.accelerator == "parabricks" and not self.parabricks_config.enabled:
            raise RuntimeError(
                "NVIDIA Parabricks GPU acceleration requested, but PARABRICKS_ENABLED is false."
            )

        backend = SlurmBackend(self.slurm_config)
        backend.sync_inputs(project_dir, project_id, emit_log)

        script_content = backend.generate_sbatch_script(
            project_id=project_id,
            project_name=project_name,
            input_type=input_type,
            params=params,
            step_plan=step_plan,
        )
        slurm_job_id = backend.submit(project_dir, project_id, script_content, emit_log)
        if on_slurm_job_id is not None:
            on_slurm_job_id(slurm_job_id)

        next_line = 1
        poll_interval = max(1.0, self.step_delay_seconds)
        while True:
            if self._should_cancel(cancel_event, is_cancelled):
                emit_log(f"[SLURM] Cancelling Slurm job {slurm_job_id} via scancel...")
                backend.cancel(slurm_job_id)
                raise PipelineCancelledError(f"Slurm job {slurm_job_id} cancelled by user.")

            new_lines = backend.tail_remote_log(project_dir, project_id, slurm_job_id, next_line)
            for line in new_lines:
                next_line += 1
                emit_log(line)
                marker = parse_step_marker(line)
                if marker:
                    step_key, st, msg = marker
                    step_statuses[step_key] = st
                    on_step_update(step_key, st, msg)

            remote_state = backend.poll_status(slurm_job_id)
            if remote_state == "completed":
                # Flush any final lines
                for line in backend.tail_remote_log(project_dir, project_id, slurm_job_id, next_line):
                    next_line += 1
                    emit_log(line)
                    marker = parse_step_marker(line)
                    if marker:
                        step_key, st, msg = marker
                        step_statuses[step_key] = st
                        on_step_update(step_key, st, msg)
                backend.sync_results(project_dir, project_id, emit_log)
                return slurm_job_id
            if remote_state == "cancelled":
                raise PipelineCancelledError(f"Slurm job {slurm_job_id} was cancelled on workstation.")
            if remote_state == "failed":
                backend.sync_results(project_dir, project_id, emit_log)
                raise RuntimeError(f"Slurm job {slurm_job_id} failed on workstation. Inspect pipeline.log.")

            self._sleep_or_cancel(poll_interval, cancel_event, is_cancelled)
