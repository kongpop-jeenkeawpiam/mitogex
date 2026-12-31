"""Runs the shared pipeline scripts with stub tools, called the way the web platform and the desktop app call them.

Checks which files and sample names the tools are given. Both apps use the same `scripts/` folder.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from app.pipeline.definitions import PipelineParameters, resolve_steps
from app.pipeline.orchestrator import PipelineOrchestrator, _find_fastq_pairs
from app.pipeline.parabricks import ParabricksConfig
from app.pipeline.slurm_backend import SlurmBackend, SlurmConfig
from app.pipeline.workspace import WorkspaceManager

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
STUB = Path(__file__).resolve().parent / "stubs" / "stub-tool.sh"
TOOLS = (
    "bwa samtools java fastp fastqc multiqc qualimap perl python jq iqtree2 conda pbrun".split()
)
WEB_STEPS = "qc alignment sort_markdup alignment_quality variant_calling annotation haplogroups phylogenetic_tree".split()


class Pipeline:
    """An installation with stub tools. `root` is what the scripts get as their first argument."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.tmp = tmp_path
        self.root = tmp_path / "mitogex"
        self.calls_file = tmp_path / "calls"
        self.output = ""
        shutil.copytree(SCRIPTS, self.root / "Software" / "scripts")
        for page in (self.root / "Software" / "scripts" / "Web").glob("*.sh"):
            page.write_text("echo page\n")
        for tool in TOOLS:
            self._tool(tmp_path / "bin" / tool)
        self._tool(self.root / "Software" / "haplogrep3" / "haplogrep3")
        reference = self.root / "Software" / "References" / "hg38" / "Homo_sapiens_assembly38.fasta"
        reference.parent.mkdir(parents=True)
        reference.touch()
        # Both apps create this folder before they run a script.
        (self.root / "Results" / "Web").mkdir(parents=True)
        # Its path holds _1 on purpose: that must not be mistaken for a read number.
        self.input = tmp_path / "batch_1" / "reads"
        self.input.mkdir(parents=True)
        monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}:{os.environ['PATH']}")
        monkeypatch.setenv("CALLS", str(self.calls_file))
        monkeypatch.setenv("STUB", str(STUB))

    @staticmethod
    def _tool(path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('#!/bin/bash\nsource "$STUB"\n')
        path.chmod(0o755)

    def script(self, name: str, *arguments: object) -> int:
        command = ["bash", str(self.root / "Software" / "scripts" / name), str(self.root), *map(str, arguments)]
        done = subprocess.run(
            command, cwd=self.root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
        )
        self.output = done.stdout
        return done.returncode

    def run(self, name: str, *arguments: object) -> None:
        assert self.script(name, *arguments) == 0, f"{name} failed:\n{self.output}"

    def choose(self, folder: Path) -> None:
        self.run("select_dir.sh", 4, folder)

    def calls(self, pattern: str) -> list[str]:
        """First group of every match in the recorded calls, in order."""
        return re.findall(pattern, self.calls_file.read_text(), re.MULTILINE)

    def aligned_reads(self) -> list[str]:
        return self.calls(r"^bwa mem .*assembly38.fasta (.*)$")

    def read_groups(self) -> list[str]:
        return self.calls(r"^java .* RGSM=(\S+)")

    def called_variants(self) -> list[str]:
        return self.calls(r"^java .* -m \S*/(\S+)_output.json$")

    def annotated(self) -> list[str]:
        return self.calls(r"^perl \S*convert2annovar.pl .*/(\S+).sort.final.split.vcf$")

    def classified(self) -> list[str]:
        return self.calls(r"^haplogrep3 .*/(\S+).txt .*$")

    def tree(self, project: str) -> list[str]:
        fasta = self.root / "Results" / "Phylogenetic" / f"{project}.fasta"
        return [line[1:] for line in fasta.read_text().splitlines()]

    def trimmed(self, sample: str) -> Path:
        return self.root / "Results" / "Fastp" / sample

    def earlier_run(self, sample: str) -> None:
        """Output of every step for a sample of an earlier project."""
        reads(self.trimmed(sample), sample)
        for path in (
            f"FastQC/{sample}/{sample}_1_fastqc.zip",
            f"BAM_rCRS/{sample}.bam",
            f"Sort_rCRS/{sample}.sort.bam",
            f"Main_analysis_pipeline_output/Align/{sample}.sort.realigned.bam",
            f"Main_analysis_pipeline_output/VCF/{sample}.sort.final.split.vcf",
            f"Haplogroup/{sample}.fasta",
        ):
            file = self.root / "Results" / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(">old\n")

    def assert_untouched(self, sample: str) -> None:
        tools = "bwa|java|fastp|fastqc|multiqc|qualimap|perl|haplogrep3|pbrun"
        assert self.calls(rf"^((?:{tools}) .*\b{sample}\b.*)$") == []


@pytest.fixture()
def pipeline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Pipeline:
    return Pipeline(tmp_path, monkeypatch)


def reads(folder: Path, *samples: str, first: str = "_1.fastq.gz", second: str = "_2.fastq.gz") -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for sample in samples:
        (folder / f"{sample}{first}").touch()
        (folder / f"{sample}{second}").touch()


def bams(folder: Path, *samples: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for sample in samples:
        (folder / f"{sample}.bam").touch()


def pair(folder: Path, sample: str) -> str:
    return f"{folder / sample}_1.fastq.gz {folder / sample}_2.fastq.gz"


def desktop_steps(p: Pipeline, folder: Path, *, bam: bool = False, variants: bool = True) -> None:
    """The commands of RunPlan.java for chosen steps, in its argument order."""
    p.choose(folder)
    if not bam:
        p.run("align_rCRS.sh", 4, folder, 30)
    p.run("sort_rCRS.sh", 4, "-Xmx8g", "demo", folder if bam else f"{p.root}/Results/BAM_rCRS")
    if variants:
        p.run("mitPipeline_rCRS.sh", 4)
        p.run("annotate_rCRS.sh", 4)
        p.run("alignQuality_rCRS.sh", 4, "Main_analysis_pipeline_output/Align")
        p.run("haplogroupClassifier_rCRS.sh", 4)
        p.run("phylogenetic_rCRS.sh", 4, "demo")


def web_project(p: Pipeline) -> tuple[PipelineOrchestrator, Path, Path]:
    """A project workspace of the web platform that links to the installation, as in production."""
    repository = p.tmp / "repository"
    if not repository.exists():
        repository.mkdir()
        (repository / "Software").symlink_to(p.root / "Software")
        (repository / "scripts").symlink_to(p.root / "Software" / "scripts")
    workspaces = WorkspaceManager(data_root=p.tmp / "data", mitogex_root=repository)
    project = workspaces.prepare_job_workspace("proj-1")
    return PipelineOrchestrator(workspaces, mode="real"), project, workspaces.get_uploads_dir("proj-1")


def web_steps(p: Pipeline, input_type: str, steps: list[str] | None = None, **parameters: object) -> Path:
    """Runs steps through the orchestrator itself, so its argument order is what gets tested."""
    orchestrator, project, uploads = web_project(p)
    results = project / "Results"
    results.mkdir(exist_ok=True)
    for step in steps or WEB_STEPS:
        if input_type == "bam" and step in ("qc", "alignment"):
            continue
        orchestrator._run_real_step(
            step_key=step,
            project_dir=project,
            uploads_dir=uploads,
            results_dir=results,
            project_name="demo",
            input_type=input_type,
            samples=[],
            params=PipelineParameters(mode="quick", qc_tool="fastp", threads=4, **parameters),
            emit_log=lambda line: None,
            cancel_event=threading.Event(),
            is_cancelled=None,
        )
    p.root = project
    return uploads


def slurm_job(p: Pipeline, accelerator: str) -> None:
    """Runs the generated Slurm job script on this machine."""
    parabricks = ParabricksConfig(enabled=True, runtime="native")
    config = SlurmConfig(
        remote_workdir=str(p.tmp / "data"), remote_mitogex_root=str(p.tmp / "repository"), parabricks=parabricks
    )
    params = PipelineParameters(mode="quick", qc_tool="fastp", compute_backend="slurm", accelerator=accelerator)
    job = SlurmBackend(config).generate_sbatch_script(
        project_id="proj-1", project_name="demo", input_type="fastq", params=params, step_plan=resolve_steps(params, "fastq", 3)
    )
    done = subprocess.run(["bash", "-c", job], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    assert done.returncode == 0, done.stdout


def test_scripts_have_unix_line_endings() -> None:
    for file in SCRIPTS.rglob("*"):
        if file.suffix in {".sh", ".py", ".wdl"}:
            assert b"\r" not in file.read_bytes(), file


def test_scripts_and_web_platform_agree_on_names_and_pairs(pipeline: Pipeline) -> None:
    folder = pipeline.input
    reads(folder, "patient_01", "patient_10", "patient_1_x", "dotted.2")
    reads(folder, "plain_1", first="_1.fastq", second="_2.fastq")
    reads(folder, "short", first="_1.fq.gz", second="_2.fq.gz")
    reads(folder, "shorter", first="_1.fq", second="_2.fq")
    reads(folder, "case_3", first="_R1.fastq.gz", second="_R2.fastq.gz")
    reads(folder, "case_4", first="_R1.fastq", second="_R2.fastq")
    reads(folder, "S1_L001", first="_R1_001.fastq.gz", second="_R2_001.fastq.gz")
    for odd in ("lonely_1.fastq.gz", "lonely2_2.fastq.gz", "nothing.fastq.gz", "notes.txt", "calls_1.vcf.gz"):
        (folder / odd).touch()
    pipeline.choose(folder)

    listing = subprocess.run(
        ["bash", "-c", 'source "$0/samples.sh"; load_samples "$1" fastq >&2; for s in "${SAMPLES[@]}"; do echo "$s ${READ1[$s]} ${READ2[$s]}"; done',
         str(SCRIPTS), str(pipeline.root)],
        capture_output=True, text=True, check=True,
    ).stdout.splitlines()

    assert sorted(listing) == sorted(f"{sample} {r1} {r2}" for sample, r1, r2 in _find_fastq_pairs(folder))
    assert len(listing) == 10
    second_reads = (pipeline.root / "Software/file_log/file_log_R2.txt").read_text().split()
    assert str(folder / "patient_10_2.fastq.gz") in second_reads
    assert str(folder / "patient_10_2.fastq.gz") not in (pipeline.root / "Software/file_log/file_log.txt").read_text().split()


def test_desktop_steps_analyse_only_the_chosen_folder(pipeline: Pipeline) -> None:
    samples = ["index_case", "patient_01", "patient_02", "patient_10"]
    reads(pipeline.input, *samples)
    pipeline.earlier_run("former")

    desktop_steps(pipeline, pipeline.input)

    assert pipeline.aligned_reads() == [pair(pipeline.input, s) for s in samples]
    assert pipeline.read_groups() == samples
    assert pipeline.called_variants() == samples
    assert pipeline.annotated() == samples
    assert pipeline.calls(r"^qualimap bamqc -bam \S*/(\S+).sort.realigned.bam .*$") == samples
    assert pipeline.classified() == samples
    assert pipeline.tree("demo") == samples
    pipeline.assert_untouched("former")


def test_web_steps_analyse_the_uploads(pipeline: Pipeline) -> None:
    _, _, uploads = web_project(pipeline)
    reads(uploads, "patient_01", "patient_10")
    reads(uploads, "case_3", first="_R1.fastq.gz", second="_R2.fastq.gz")
    samples = ["case_3", "patient_01", "patient_10"]

    web_steps(pipeline, "fastq")

    assert sorted(pipeline.aligned_reads()) == [pair(pipeline.trimmed(s), s) for s in samples]
    assert sorted(pipeline.read_groups()) == samples
    assert sorted(pipeline.called_variants()) == samples
    assert sorted(pipeline.annotated()) == samples
    assert sorted(pipeline.classified()) == samples
    assert sorted(pipeline.tree("demo")) == samples


def test_web_steps_see_files_uploaded_after_the_first_run(pipeline: Pipeline) -> None:
    installation = pipeline.root
    _, _, uploads = web_project(pipeline)
    reads(uploads, "patient_01")
    web_steps(pipeline, "fastq", ["qc", "alignment"])
    pipeline.root = installation
    reads(uploads, "patient_02")
    pipeline.calls_file.write_text("")

    web_steps(pipeline, "fastq", ["qc", "alignment", "sort_markdup"])

    assert pipeline.read_groups() == ["patient_01", "patient_02"]


@pytest.mark.parametrize("accelerator", ["cpu", "parabricks"])
def test_slurm_job_keeps_full_sample_names(pipeline: Pipeline, accelerator: str) -> None:
    _, project, uploads = web_project(pipeline)
    reads(uploads, "patient_01", "patient_02")
    reads(uploads, "case_3", first="_R1.fastq.gz", second="_R2.fastq.gz")
    samples = ["case_3", "patient_01", "patient_02"]

    slurm_job(pipeline, accelerator)

    pipeline.root = project
    trimmed = [pair(pipeline.trimmed(s), s) for s in samples]
    if accelerator == "cpu":
        assert sorted(pipeline.aligned_reads()) == trimmed
        assert sorted(pipeline.read_groups()) == samples
    else:
        assert sorted(pipeline.calls(r"^pbrun fq2bam .* --in-fq (\S+ \S+) .*$")) == trimmed
        assert sorted(pipeline.calls(r"^pbrun fq2bam .* --read-group-sm (\S+) .*$")) == samples
    assert sorted(pipeline.called_variants()) == samples
    assert sorted(pipeline.tree("demo")) == samples


@pytest.mark.parametrize("arguments", [("demo",), ("demo", "demo"), ("", "demo")])
def test_tree_is_named_after_the_project_for_every_caller(pipeline: Pipeline, arguments: tuple[str, ...]) -> None:
    """The desktop app passes the name third, or third and fourth. The web platform passes it fourth, after an empty third."""
    samples = ["patient_01", "patient_02", "patient_03"]
    reads(pipeline.input, *samples)
    for sample in samples:
        pipeline.earlier_run(sample)

    pipeline.choose(pipeline.input)
    pipeline.run("phylogenetic_rCRS.sh", 4, *arguments)

    assert len(pipeline.tree("demo")) == 3


def test_quality_of_sorted_files_covers_only_the_chosen_folder(pipeline: Pipeline) -> None:
    reads(pipeline.input, "patient_01")
    pipeline.earlier_run("former")
    (pipeline.root / "Results/Sort_rCRS/patient_01.sort.bam").touch()

    pipeline.choose(pipeline.input)
    pipeline.run("alignQuality_rCRS.sh", 4, "Sort_rCRS")

    assert pipeline.calls(r"^qualimap bamqc .* -outdir (\S+) .*$") == [f"{pipeline.root}/Results/AlignmentQuality/patient_01.sort"]


def test_trimmed_reads_are_used_only_when_they_come_from_the_chosen_files(pipeline: Pipeline) -> None:
    reads(pipeline.input, "patient_01", "patient_02")
    pipeline.choose(pipeline.input)
    pipeline.run("qualityControl_Fastp_rCRS.sh", 4)
    assert pipeline.calls(r"^fastp -i (.*) -o .*$") == [
        pair(pipeline.input, s).replace(" ", " -I ") for s in ("patient_01", "patient_02")
    ]
    (pipeline.trimmed("patient_02") / "patient_02_2.fastq.gz").unlink()

    pipeline.run("align_rCRS.sh", 4, pipeline.input, 30)
    assert pipeline.aligned_reads() == [pair(pipeline.trimmed("patient_01"), "patient_01"), pair(pipeline.input, "patient_02")]

    # Another folder with a sample of the same name must not get the trimmed reads of this one.
    other = pipeline.tmp / "other"
    reads(other, "patient_01")
    pipeline.choose(other)
    pipeline.run("align_rCRS.sh", 4, other, 30)
    assert pipeline.aligned_reads()[2:] == [pair(other, "patient_01")]

    # An input file that was replaced after trimming makes the trimmed reads out of date.
    later = (pipeline.trimmed("patient_01") / "patient_01_1.fastq.gz").stat().st_mtime + 10
    os.utime(pipeline.input / "patient_01_2.fastq.gz", (later, later))
    pipeline.choose(pipeline.input)
    pipeline.run("align_rCRS.sh", 4, pipeline.input, 30)
    assert pipeline.aligned_reads()[3] == pair(pipeline.input, "patient_01")


def test_recommended_desktop_run_analyses_only_the_chosen_folder(pipeline: Pipeline) -> None:
    samples = ["patient_01", "patient_10", "patient_1_x"]
    reads(pipeline.input, *samples)
    pipeline.earlier_run("former")

    pipeline.choose(pipeline.input)
    pipeline.run("pipeline_rCRS.sh", 4, "demo", "fastp", pipeline.input)

    assert pipeline.calls(r"^fastp -i (.*) -o .*$") == [pair(pipeline.input, s).replace(" ", " -I ") for s in samples]
    assert pipeline.aligned_reads() == [pair(pipeline.trimmed(s), s) for s in samples]
    assert pipeline.read_groups() == samples
    assert sorted(pipeline.called_variants()) == sorted(samples)
    assert pipeline.classified() == samples
    assert pipeline.tree("demo") == samples
    assert_stages_visible(pipeline.output)
    pipeline.assert_untouched("former")


def test_recommended_desktop_run_with_fastqc_reads_the_chosen_files(pipeline: Pipeline) -> None:
    reads(pipeline.input, "patient_01")
    reads(pipeline.input, "patient_02", first="_1.fq", second="_2.fq")
    # Trimmed earlier from these very files, but this run does not ask for trimming.
    pipeline.choose(pipeline.input)
    pipeline.run("qualityControl_Fastp_rCRS.sh", 4)

    pipeline.run("pipeline_rCRS.sh", 4, "demo", "fastqc", pipeline.input)

    second = pipeline.input / "patient_02"
    assert pipeline.aligned_reads() == [pair(pipeline.input, "patient_01"), f"{second}_1.fq {second}_2.fq"]
    assert pipeline.calls(r"^fastqc .*/FastQC/(\S+)$") == ["patient_01", "patient_01", "patient_02", "patient_02"]
    # Two samples are too few for a tree, but the report pages must still be written.
    assert "At least 3 FASTA files are required" in pipeline.output
    assert (pipeline.root / "Results/Web/index.html").exists()
    assert (pipeline.root / "Results/Web/sample_patient_02.html").exists()


def test_fastqc_files_each_sample_under_its_full_name(pipeline: Pipeline) -> None:
    reads(pipeline.input, "patient_01", "patient.2")
    pipeline.earlier_run("former")

    pipeline.choose(pipeline.input)
    pipeline.run("qualityControl_FastQC_rCRS.sh", 4)

    assert sorted(pipeline.calls(r"^fastqc .*/FastQC/(\S+)$")) == ["patient.2", "patient.2", "patient_01", "patient_01"]
    folders = pipeline.calls(r"^multiqc (.*) -f -o .*$")[0].split()
    assert sorted(folders) == [f"{pipeline.root}/Results/FastQC/{s}" for s in ("patient.2", "patient_01")]


def test_desktop_bam_files_go_through_the_steps_one_by_one(pipeline: Pipeline) -> None:
    samples = ["patient_01", "patient_02", "patient_1"]
    bams(pipeline.input, *samples)
    pipeline.earlier_run("former")

    desktop_steps(pipeline, pipeline.input, bam=True)

    assert pipeline.calls(r"^java .* I=(\S+) .*$") == [f"{pipeline.input / s}.bam" for s in samples]
    assert pipeline.read_groups() == samples
    assert pipeline.called_variants() == samples
    assert pipeline.annotated() == samples
    assert pipeline.tree("demo") == samples
    pipeline.assert_untouched("former")


def test_web_bam_files_go_through_the_steps(pipeline: Pipeline) -> None:
    samples = ["patient_01", "patient_02", "patient_1"]
    _, _, uploads = web_project(pipeline)
    bams(uploads, *samples)

    web_steps(pipeline, "bam")

    assert pipeline.calls(r"^java .* I=(\S+) .*$") == [f"{uploads / s}.bam" for s in samples]
    assert pipeline.called_variants() == samples
    assert pipeline.tree("demo") == samples


def test_recommended_desktop_bam_run_analyses_only_the_bam_files(pipeline: Pipeline) -> None:
    samples = ["patient_01", "patient_02", "patient_03"]
    bams(pipeline.input, *samples)
    reads(pipeline.input, "extra")
    pipeline.earlier_run("former")

    pipeline.choose(pipeline.input)
    pipeline.run("BAM_pipeline_rCRS.sh", 4, "demo", "fastp", pipeline.input)

    assert pipeline.calls(r"^java .* I=(\S+) .*$") == [f"{pipeline.input / s}.bam" for s in samples]
    assert pipeline.read_groups() == samples
    assert pipeline.called_variants() == samples
    assert pipeline.tree("demo") == samples
    assert_stages_visible(pipeline.output)
    pipeline.assert_untouched("former")


def test_each_app_decides_what_a_folder_with_bam_and_fastq_is(pipeline: Pipeline) -> None:
    """The desktop app treats it as BAM input, the web platform as FASTQ input."""
    reads(pipeline.input, "patient_01")
    bams(pipeline.input, "patient_02")
    desktop_steps(pipeline, pipeline.input, bam=True)
    assert pipeline.read_groups() == pipeline.called_variants() == ["patient_02"]

    pipeline.calls_file.write_text("")
    _, _, uploads = web_project(pipeline)
    reads(uploads, "patient_01")
    bams(uploads, "patient_02")
    web_steps(pipeline, "fastq")
    assert pipeline.read_groups() == pipeline.called_variants() == ["patient_01"]


def test_incomplete_pairs_are_skipped_even_with_older_results(pipeline: Pipeline) -> None:
    reads(pipeline.input, "patient_01", "patient_02")
    (pipeline.input / "patient_02_2.fastq.gz").unlink()
    bams(pipeline.root / "Results/BAM_rCRS", "patient_02")

    desktop_steps(pipeline, pipeline.input, variants=False)

    assert pipeline.read_groups() == ["patient_01"]


def test_a_step_with_nothing_to_read_fails_and_says_why(pipeline: Pipeline) -> None:
    reads(pipeline.input, "patient_01")
    pipeline.earlier_run("former")
    assert pipeline.script("align_rCRS.sh", 4, pipeline.input, 30) != 0
    assert "select_dir.sh" in pipeline.output

    pipeline.choose(pipeline.input)
    for step in ("sort_rCRS.sh", "mitPipeline_rCRS.sh", "annotate_rCRS.sh", "haplogroupClassifier_rCRS.sh"):
        assert pipeline.script(step, 4, "-Xmx8g", "demo", f"{pipeline.root}/Results/BAM_rCRS") != 0, step
        assert "[ERROR]" in pipeline.output and "patient_01" in pipeline.output, pipeline.output


@pytest.mark.parametrize("script", [("align_rCRS.sh", 4, "reads", 30), ("pipeline_rCRS.sh", 4, "demo", "none", "reads")])
@pytest.mark.parametrize("broken", ["bwa", "samtools"])
def test_failed_alignment_leaves_no_bam_file(pipeline: Pipeline, script: tuple[object, ...], broken: str) -> None:
    """Later steps take any .bam file in BAM_rCRS, so a truncated one must never be there."""
    reads(pipeline.input, "patient_01")
    pipeline.choose(pipeline.input)
    tools = {"bwa": "echo '[M::process] read 2 sequences' >&2; echo record", "samtools": "cat"}
    for tool, body in tools.items():
        (pipeline.tmp / "bin" / tool).write_text(f"#!/bin/bash\n{body}\nexit {3 if tool == broken else 0}\n")

    assert pipeline.script(*script) == 3

    # StageTracker.java shows the alignment stage by this line.
    assert re.search(r"^\[M::process", pipeline.output, re.MULTILINE)
    assert list((pipeline.root / "Results" / "BAM_rCRS").iterdir()) == []


def test_alignment_streams_into_the_bam_file(pipeline: Pipeline) -> None:
    reads(pipeline.input, "patient_01", "patient_02")
    pipeline.choose(pipeline.input)
    (pipeline.tmp / "bin" / "bwa").write_text('#!/bin/bash\necho "record of ${!#}"\n')
    (pipeline.tmp / "bin" / "samtools").write_text("#!/bin/bash\ncat\n")

    pipeline.run("align_rCRS.sh", 4, pipeline.input, 30)

    results = pipeline.root / "Results"
    assert {file.name: file.read_text() for file in (results / "BAM_rCRS").iterdir()} == {
        f"{sample}.bam": f"record of {pipeline.input / sample}_2.fastq.gz\n" for sample in ("patient_01", "patient_02")
    }
    assert list(results.rglob("*.sam")) == []


def assert_stages_visible(output: str) -> None:
    """StageTracker.java follows a recommended run by these lines, in this order."""
    stages = [
        r"^All JSON files generated",
        r"^Processing .*\.sort\.final\.split\.vcf$",
        r"^Directory .*/Results/AlignmentQuality/",
        r"^Haplogroup processing ",
        r"^Directory .*/Results/Phylogenetic/",
    ]
    positions = [match.start() if (match := re.search(stage, output, re.MULTILINE)) else -1 for stage in stages]
    assert -1 not in positions and positions == sorted(positions), dict(zip(stages, positions))
