"""Comprehensive unit tests for the MitoGEx pipeline engine package."""

from __future__ import annotations

import sys
import threading
from pathlib import Path
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from app.pipeline.celery_app import celery_app
from app.pipeline.definitions import (
    PIPELINE_STEPS,
    STEP_KEYS,
    PipelineParameters,
    resolve_steps,
)
from app.pipeline.mock_data import (
    DEFAULT_DEMO_SAMPLES,
    MITIMPACT_COLUMNS,
    generate_demo_results,
)
from app.pipeline.orchestrator import PipelineOrchestrator, detect_samples_from_uploads
from app.pipeline.parsers import (
    classify_predictor,
    extract_pubmed_ids,
    list_downloadable_artifacts,
    list_third_party_reports,
    map_gene_group,
    parse_haplogroups,
    parse_phylogenetic_tree,
    parse_project_summary,
    parse_sample_variants,
)
from app.pipeline.tasks import dispatch_pipeline_run
from app.pipeline.workspace import PathTraversalError, WorkspaceManager


# ---------------------------------------------------------------------------
# 1. Pipeline definitions, validation, and dependency resolution
# ---------------------------------------------------------------------------


def test_canonical_pipeline_steps_order() -> None:
    assert len(PIPELINE_STEPS) == 9
    assert STEP_KEYS == (
        "qc",
        "alignment",
        "sort_markdup",
        "alignment_quality",
        "variant_calling",
        "annotation",
        "haplogroups",
        "phylogenetic_tree",
        "contamination",
    )
    assert [step["order"] for step in PIPELINE_STEPS] == list(range(1, 10))


def test_pipeline_parameters_validation_and_immutability() -> None:
    params = PipelineParameters(mode="quick", qc_tool="fastqc", threads=8)
    eff = params.effective()

    # Original model must remain unchanged (immutability)
    assert params.enable_fastqc is False
    assert params.bwa_threads == 4

    # Effective model propagates quick-mode settings
    assert eff.enable_fastqc is True
    assert eff.enable_fastp is False
    assert eff.fastqc_threads == 8
    assert eff.bwa_threads == 8
    assert eff.qualimap_threads == 8

    with pytest.raises(ValidationError):
        PipelineParameters(threads=0)
    with pytest.raises(ValidationError):
        PipelineParameters(fastp_quality_phred=99)
    with pytest.raises(ValidationError):
        PipelineParameters(gatk_memory_gb=1)


def test_resolve_steps_fastq_cohort_enables_all() -> None:
    params = PipelineParameters(mode="quick", qc_tool="fastp", threads=4)
    plan = resolve_steps(params, input_type="fastq", sample_count=6)
    by_key = {s["key"]: s for s in plan}

    assert all(step["enabled"] for step in plan)
    assert all(step["skip_reason"] is None for step in plan)
    assert by_key["qc"]["tool"] == "fastp + MultiQC"
    assert by_key["alignment_quality"]["notice"] is None


def test_resolve_steps_bam_skips_qc_and_alignment() -> None:
    params = PipelineParameters(mode="quick")
    plan = resolve_steps(params, input_type="bam", sample_count=4)
    by_key = {s["key"]: s for s in plan}

    assert by_key["qc"]["enabled"] is False
    assert "BAM" in (by_key["qc"]["skip_reason"] or "")
    assert by_key["alignment"]["enabled"] is False
    assert "BAM" in (by_key["alignment"]["skip_reason"] or "")
    assert by_key["sort_markdup"]["enabled"] is True
    assert by_key["phylogenetic_tree"]["enabled"] is True


def test_resolve_steps_sample_count_thresholds() -> None:
    params = PipelineParameters(mode="quick")

    plan_two = resolve_steps(params, input_type="fastq", sample_count=2)
    by_two = {s["key"]: s for s in plan_two}
    assert by_two["alignment_quality"]["notice"] is None
    assert by_two["phylogenetic_tree"]["enabled"] is False
    assert "at least 3 samples" in (by_two["phylogenetic_tree"]["skip_reason"] or "")

    plan_one = resolve_steps(params, input_type="fastq", sample_count=1)
    by_one = {s["key"]: s for s in plan_one}
    assert by_one["alignment_quality"]["enabled"] is True
    assert "at least 2 samples" in (by_one["alignment_quality"]["notice"] or "")
    assert by_one["phylogenetic_tree"]["enabled"] is False


def test_resolve_steps_mutect2_and_haplogrep_cascades() -> None:
    params_no_mutect = PipelineParameters(mode="advanced", enable_mutect2=False)
    by_mutect = {
        s["key"]: s for s in resolve_steps(params_no_mutect, input_type="fastq", sample_count=6)
    }
    assert by_mutect["variant_calling"]["enabled"] is False
    for downstream in ("annotation", "haplogroups", "phylogenetic_tree", "contamination"):
        assert by_mutect[downstream]["enabled"] is False
        assert "Mutect2" in (by_mutect[downstream]["skip_reason"] or "")

    params_no_haplo = PipelineParameters(mode="advanced", enable_haplogrep=False)
    by_haplo = {
        s["key"]: s for s in resolve_steps(params_no_haplo, input_type="fastq", sample_count=6)
    }
    assert by_haplo["annotation"]["enabled"] is True
    assert by_haplo["contamination"]["enabled"] is True
    assert by_haplo["haplogroups"]["enabled"] is False
    assert by_haplo["phylogenetic_tree"]["enabled"] is False
    assert "Haplogroups" in (by_haplo["phylogenetic_tree"]["skip_reason"] or "")


# ---------------------------------------------------------------------------
# 2. Workspace isolation and path traversal protection
# ---------------------------------------------------------------------------


def test_workspace_isolation_and_cleanup(tmp_path: Path) -> None:
    mitogex_root = tmp_path / "repo"
    (mitogex_root / "scripts").mkdir(parents=True)
    (mitogex_root / "Software" / "gatk").mkdir(parents=True)
    (mitogex_root / "Software" / "file_log").mkdir(parents=True)
    (mitogex_root / "Software" / "file_log" / "shared_stale.txt").write_text("stale", encoding="utf-8")

    wm = WorkspaceManager(data_root=tmp_path / "data", mitogex_root=mitogex_root)
    p1 = wm.prepare_job_workspace("proj-alpha")
    p2 = wm.prepare_job_workspace("proj-beta")

    assert p1 != p2
    assert (p1 / "Results").is_dir()
    assert (p1 / "Logs").is_dir()
    assert (p1 / "Software" / "file_log").is_dir()
    # Isolated file_log must NOT inherit shared stale files
    assert not (p1 / "Software" / "file_log" / "shared_stale.txt").exists()

    (p1 / "Results" / "sample.txt").write_text("hello world", encoding="utf-8")
    assert wm.get_workspace_size("proj-alpha") >= len("hello world")
    reclaimed = wm.cleanup_project_workspace("proj-alpha")
    assert reclaimed >= len("hello world")
    assert not p1.exists()
    assert p2.exists()


def test_workspace_path_traversal_protection(tmp_path: Path) -> None:
    wm = WorkspaceManager(data_root=tmp_path / "data", mitogex_root=tmp_path / "repo")
    wm.prepare_job_workspace("proj-safe")

    valid_file = wm.get_results_dir("proj-safe") / "MultiQC" / "multiqc_report.html"
    valid_file.parent.mkdir(parents=True, exist_ok=True)
    valid_file.write_text("<html>ok</html>", encoding="utf-8")

    resolved = wm.safe_resolve_result_file("proj-safe", "MultiQC/multiqc_report.html")
    assert resolved == valid_file.resolve()

    bad_paths = [
        "",
        "..",
        "../Logs/pipeline.log",
        "MultiQC/../../etc/passwd",
        "/etc/passwd",
        "C:\\Windows\\win.ini",
        "MultiQC\\multiqc_report.html",
        "MultiQC/report.html\x00.txt",
    ]
    for bad in bad_paths:
        with pytest.raises(PathTraversalError):
            wm.safe_resolve_result_file("proj-safe", bad)

    for bad_project_id in ("../escape", "a/b", "a\\b", "", "proj\x00id"):
        with pytest.raises(PathTraversalError):
            wm.get_project_dir(bad_project_id)


# ---------------------------------------------------------------------------
# 3. Mock dataset generation & parsers
# ---------------------------------------------------------------------------


def test_generate_demo_results_and_parsers_end_to_end(tmp_path: Path) -> None:
    results_dir = tmp_path / "Results"
    logs_dir = tmp_path / "Logs"
    generate_demo_results(results_dir, logs_dir, project_name="Demo Cohort")

    # Verify MitImpact TSV header completeness
    tsv = results_dir / "ANNOVAR" / "TEST65015.hg38_multianno_clean.txt"
    assert tsv.is_file()
    header = tsv.read_text(encoding="utf-8").splitlines()[0].split("\t")
    assert header == MITIMPACT_COLUMNS

    # Project summary
    summary = parse_project_summary(results_dir, project_name="Demo Cohort")
    assert summary["sample_count"] == 6
    assert summary["reference"] == "GRCh38 (rCRS)"
    assert summary["total_variants"] >= 60
    assert summary["disease_associated_count"] >= 6
    assert [s["name"] for s in summary["samples"]] == DEFAULT_DEMO_SAMPLES
    assert summary["samples"][0]["reports_available"]["multiqc"] is True
    assert summary["samples"][0]["reports_available"]["multi_sample_qualimap"] is True

    # Variants + predictors + PubMed + gene groups
    all_positions: set[int] = set()
    all_groups: set[str] = set()
    for sample in DEFAULT_DEMO_SAMPLES:
        variants = parse_sample_variants(results_dir, sample)
        assert len(variants) >= 10
        for v in variants:
            all_positions.add(v["position"])
            all_groups.add(v["gene_group"])

    for required_pos in (73, 263, 3243, 3460, 4769, 7028, 8344, 8860, 11778, 13708, 15326):
        assert required_pos in all_positions

    assert {"D-loop", "rRNA", "ND", "CO", "ATP", "CYB", "tRNA"}.issubset(all_groups)

    s1_variants = parse_sample_variants(results_dir, "TEST65015")
    melas = next(v for v in s1_variants if v["position"] == 3243)
    assert melas["gene"] == "MT-TL1"
    assert melas["gene_group"] == "tRNA"
    assert melas["has_disease_record"] is True
    assert "2102618" in melas["pubmed_ids"]
    assert melas["predictors"]["pathogenicity"]["MLC"]["severity"] == "pathogenic"

    s2_variants = parse_sample_variants(results_dir, "TEST65016")
    lhon = next(v for v in s2_variants if v["position"] == 11778)
    assert lhon["aa_change"] == "p.R340H"
    assert lhon["predictors"]["pathogenicity"]["AlphaMissense"]["severity"] == "pathogenic"
    assert lhon["predictors"]["meta_predictors"]["CADD"]["severity"] == "pathogenic"
    assert lhon["predictors"]["cancer_specific"]["CHASM"]["severity"] == "pathogenic"

    # Haplogroups
    hg = parse_haplogroups(results_dir)
    assert hg["total_samples"] == 6
    assert len(hg["clusters"]) == 6
    assert all(len(c["populations"]) > 0 for c in hg["clusters"])
    assert hg["samples"][0]["haplogroup"] == "H2a2a1"
    assert hg["samples"][0]["quality_pct"] == pytest.approx(98.5, abs=0.1)

    # Phylogenetic tree
    tree = parse_phylogenetic_tree(results_dir)
    assert tree["available"] is True
    assert tree["format"] == "newick"
    assert tree["sample_count"] == 6
    assert tree["newick"] is not None and tree["newick"].endswith(";")
    for sample in DEFAULT_DEMO_SAMPLES:
        assert sample in tree["newick"]

    # Third-party reports & downloadable artifacts
    reports = list_third_party_reports(results_dir)
    assert reports["cohort"]["multiqc"]["available"] is True
    assert reports["cohort"]["multi_sample_qualimap"]["available"] is True
    assert reports["samples"]["TEST65015"]["fastp"]["available"] is True
    assert reports["samples"]["TEST65015"]["fastqc_forward"]["available"] is True
    assert reports["samples"]["TEST65015"]["fastqc_reverse"]["available"] is True
    assert reports["samples"]["TEST65015"]["qualimap"]["available"] is True

    artifacts = list_downloadable_artifacts(results_dir)
    assert len(artifacts) > 20
    assert all("\\" not in a["path"] for a in artifacts)


def test_parser_helper_edge_cases() -> None:
    assert map_gene_group("MT-ND4L") == "ND"
    assert map_gene_group("MT-CO2") == "CO"
    assert map_gene_group("MT-RNR2") == "rRNA"
    assert map_gene_group("MT-ATP8") == "ATP"
    assert map_gene_group("MT-CYB") == "CYB"
    assert map_gene_group("MT-TL1") == "tRNA"
    assert map_gene_group("MT-DLOOP") == "D-loop"

    assert classify_predictor("probably damaging", "0.99")["severity"] == "pathogenic"
    assert classify_predictor("likely_pathogenic")["severity"] == "likely_pathogenic"
    assert classify_predictor("VUS+")["severity"] == "uncertain"
    assert classify_predictor("tolerated", "0.72")["severity"] == "benign"
    assert classify_predictor(".")["severity"] == "na"
    assert classify_predictor(".")["label"] == "N/A"

    pmids = extract_pubmed_ids("PMID:2102618; https://pubmed.ncbi.nlm.nih.gov/pubmed/8447315", "2102618")
    assert pmids == ["2102618", "8447315"]


def test_parse_haplogroups_reads_real_haplogrep3_quality_file(tmp_path: Path) -> None:
    haplo_dir = tmp_path / "Haplogroup"
    haplo_dir.mkdir()
    (haplo_dir / "S1.txt").write_text(
        '"SampleID"\t"Haplogroup"\t"Rank"\t"Quality"\t"Range"\n"S1"\t"M17c"\t"1"\t"0.8878"\t"1-16569"\n', encoding="utf-8"
    )
    # Header names with spaces, and a message that holds tabs of its own.
    (haplo_dir / "S1.qc.txt").write_text(
        '"SampleID"\t"Haplogroup"\t"Type"\t"Message"\t"Missing Mutations"\t"Global Private Mutations"\n'
        '"S1"\t"M17c"\t"error"\t"The sample contains 2 variants according the rCRS: 290A\t310T\t (ALIGN)"\t"930C"\t"290A 310T 709A"\n',
        encoding="utf-8",
    )

    sample = parse_haplogroups(tmp_path)["samples"][0]

    assert sample["missing_mutations"] == "930C"
    assert sample["global_private_mutations"] == "290A 310T 709A"


def test_parse_haplogroups_custom_tree_yaml_and_single_sample_limits(tmp_path: Path) -> None:
    results_dir = tmp_path / "Results"
    logs_dir = tmp_path / "Logs"
    generate_demo_results(results_dir, logs_dir, project_name="Single Sample", samples=["SOLO01"])

    tree_yaml = tmp_path / "tree.yaml"
    tree_yaml.write_text(
        """
populations:
  - id: EUR
    label: European Custom
    color: "#112233"
  - id: EAS
    label: East Asian Custom
    color: "#445566"
clusters:
  - label: H
    frequencies:
      EUR: 0.85
      EAS: 0.15
""",
        encoding="utf-8",
    )

    hg = parse_haplogroups(results_dir, tree_yaml_path=tree_yaml)
    assert hg["total_samples"] == 1
    assert hg["clusters"][0]["label"] == "H"
    assert hg["clusters"][0]["populations"][0]["label"] == "European Custom"
    assert hg["clusters"][0]["populations"][0]["color"] == "#112233"
    assert hg["clusters"][0]["populations"][0]["frequency"] == pytest.approx(0.85)

    # 1-sample run must report Multi-Sample BAM QC and Phylogenetic Tree as unavailable with clear reasons
    reports = list_third_party_reports(results_dir, sample_name="SOLO01")
    assert reports["selected_sample"] == "SOLO01"
    assert reports["cohort"]["multi_sample_qualimap"]["available"] is False
    assert "at least 2 samples" in (reports["cohort"]["multi_sample_qualimap"]["reason"] or "")

    tree = parse_phylogenetic_tree(results_dir)
    assert tree["available"] is False
    assert "at least 3 samples" in (tree["reason"] or "")


def test_orchestrator_mock_run_with_mutect2_disabled(tmp_path: Path) -> None:
    wm = WorkspaceManager(data_root=tmp_path / "data", mitogex_root=tmp_path / "repo")
    wm.prepare_job_workspace("proj-no-mutect")
    uploads = wm.get_uploads_dir("proj-no-mutect")
    for sample in ("S1", "S2", "S3"):
        (uploads / f"{sample}_1.fastq.gz").write_bytes(b"r1")
        (uploads / f"{sample}_2.fastq.gz").write_bytes(b"r2")

    orch = PipelineOrchestrator(wm, mode="mock", step_delay_seconds=0.0)
    result = orch.run_project(
        project_id="proj-no-mutect",
        project_name="QC Only",
        input_type="fastq",
        params=PipelineParameters(mode="advanced", enable_mutect2=False),
        on_step_update=lambda *_: None,
        on_log=lambda *_: None,
    )

    assert result["status"] == "completed"
    for skipped in ("variant_calling", "annotation", "haplogroups", "phylogenetic_tree", "contamination"):
        assert result["steps"][skipped] == "skipped"

    results_dir = wm.get_results_dir("proj-no-mutect")
    assert parse_sample_variants(results_dir, "S1") == []
    assert parse_haplogroups(results_dir)["total_samples"] == 0
    assert parse_phylogenetic_tree(results_dir)["available"] is False
    assert list_third_party_reports(results_dir)["cohort"]["multiqc"]["available"] is True


# ---------------------------------------------------------------------------
# 4. Orchestrator mock runs, BAM runs, cancellation, and safe subprocess
# ---------------------------------------------------------------------------


def test_orchestrator_mock_run_with_custom_fastq_samples(tmp_path: Path) -> None:
    wm = WorkspaceManager(data_root=tmp_path / "data", mitogex_root=tmp_path / "repo")
    wm.prepare_job_workspace("proj-fastq")
    uploads = wm.get_uploads_dir("proj-fastq")
    for sample in ("PAT001", "PAT002", "PAT003"):
        (uploads / f"{sample}_1.fastq.gz").write_bytes(b"mock-r1")
        (uploads / f"{sample}_2.fastq.gz").write_bytes(b"mock-r2")

    detected, detected_type = detect_samples_from_uploads(uploads)
    assert detected == ["PAT001", "PAT002", "PAT003"]
    assert detected_type == "fastq"

    orch = PipelineOrchestrator(wm, mode="mock", step_delay_seconds=0.0)
    step_events: list[tuple[str, str, str | None]] = []
    log_lines: list[str] = []

    result = orch.run_project(
        project_id="proj-fastq",
        project_name="Custom FASTQ Study",
        input_type="auto",
        params=PipelineParameters(mode="quick", qc_tool="fastp", threads=4),
        on_step_update=lambda k, st, msg: step_events.append((k, st, msg)),
        on_log=log_lines.append,
    )

    assert result["status"] == "completed"
    assert result["samples"] == ["PAT001", "PAT002", "PAT003"]
    assert (wm.get_logs_dir("proj-fastq") / "pipeline.log").is_file()
    assert len(log_lines) > 10

    summary = parse_project_summary(wm.get_results_dir("proj-fastq"))
    assert [s["name"] for s in summary["samples"]] == ["PAT001", "PAT002", "PAT003"]
    assert parse_phylogenetic_tree(wm.get_results_dir("proj-fastq"))["available"] is True


def test_orchestrator_mock_run_bam_two_samples_respects_skips(tmp_path: Path) -> None:
    wm = WorkspaceManager(data_root=tmp_path / "data", mitogex_root=tmp_path / "repo")
    wm.prepare_job_workspace("proj-bam")
    uploads = wm.get_uploads_dir("proj-bam")
    (uploads / "BAM01.bam").write_bytes(b"bam1")
    (uploads / "BAM02.bam").write_bytes(b"bam2")

    orch = PipelineOrchestrator(wm, mode="mock", step_delay_seconds=0.0)
    result = orch.run_project(
        project_id="proj-bam",
        project_name="BAM Pair Study",
        input_type="auto",
        params=PipelineParameters(mode="quick"),
        on_step_update=lambda *_: None,
        on_log=lambda *_: None,
    )

    assert result["status"] == "completed"
    assert result["input_type"] == "bam"
    assert result["steps"]["qc"] == "skipped"
    assert result["steps"]["alignment"] == "skipped"
    assert result["steps"]["phylogenetic_tree"] == "skipped"
    assert result["steps"]["annotation"] == "completed"

    results_dir = wm.get_results_dir("proj-bam")
    reports = list_third_party_reports(results_dir)
    assert reports["cohort"]["multiqc"]["available"] is False
    assert reports["cohort"]["multi_sample_qualimap"]["available"] is True
    assert parse_phylogenetic_tree(results_dir)["available"] is False


def test_orchestrator_cancellation(tmp_path: Path) -> None:
    wm = WorkspaceManager(data_root=tmp_path / "data", mitogex_root=tmp_path / "repo")
    orch = PipelineOrchestrator(wm, mode="mock", step_delay_seconds=0.01)

    seen_running: list[str] = []

    def on_step(step_key: str, status: str, _msg: str | None) -> None:
        if status == "running":
            seen_running.append(step_key)
            if len(seen_running) >= 2:
                orch.request_cancel("proj-cancel")

    result = orch.run_project(
        project_id="proj-cancel",
        project_name="Cancel Test",
        input_type="fastq",
        params=PipelineParameters(mode="quick"),
        on_step_update=on_step,
        on_log=lambda *_: None,
    )

    assert result["status"] == "cancelled"
    assert result["steps"]["qc"] == "completed"
    assert "cancelled" in result["steps"].values()


def test_orchestrator_exec_command_streams_without_shell(tmp_path: Path) -> None:
    wm = WorkspaceManager(data_root=tmp_path / "data", mitogex_root=tmp_path / "repo")
    orch = PipelineOrchestrator(wm, mode="real")
    lines: list[str] = []

    orch._exec_command(
        [sys.executable, "-c", "print('hello-mitogex'); print('line-2')"],
        cwd=tmp_path,
        emit_log=lines.append,
        cancel_event=threading.Event(),
        is_cancelled=None,
    )
    assert any("hello-mitogex" in line for line in lines)
    assert any("line-2" in line for line in lines)


# ---------------------------------------------------------------------------
# 5. Celery app configuration & local dispatch helper
# ---------------------------------------------------------------------------


def test_celery_config_and_local_dispatch() -> None:
    assert "cleanup-expired-projects-daily" in celery_app.conf.beat_schedule

    executed = threading.Event()
    recorded: list[tuple[str, str]] = []

    def fake_run(project_id: str, run_id: str) -> dict[str, str]:
        recorded.append((project_id, run_id))
        executed.set()
        return {"status": "completed"}

    with (
        patch("app.pipeline.tasks._should_use_local_thread", return_value=True),
        patch("app.pipeline.tasks.run_pipeline_task") as mock_task,
    ):
        mock_task.run.side_effect = fake_run
        task_id = dispatch_pipeline_run("proj-123", "run-456")
        assert task_id == "local-run-456"
        assert executed.wait(timeout=5.0)
        assert recorded == [("proj-123", "run-456")]


# ---------------------------------------------------------------------------
# 6. Slurm workstation backend & NVIDIA Clara Parabricks Hybrid GPU tests
# ---------------------------------------------------------------------------


def test_parabricks_fq2bam_command_builders() -> None:
    from app.pipeline.parabricks import ParabricksConfig, build_fq2bam_command

    apptainer_cmd = build_fq2bam_command(
        ParabricksConfig(
            enabled=True,
            runtime="apptainer",
            image="nvcr.io/nvidia/clara/clara-parabricks:4.3.1-1",
            num_gpus=2,
        ),
        ref_fasta="/refs/hg38.fa",
        in_r1="/data/S1_1.fastq.gz",
        in_r2="/data/S1_2.fastq.gz",
        out_bam="/data/Sort_rCRS/S1.sort.bam",
        sample_name="S1",
        project_name="Cohort 1",
        mount_dirs=["/refs", "/data"],
    )
    assert apptainer_cmd[:3] == ["apptainer", "exec", "--nv"]
    assert "docker://nvcr.io/nvidia/clara/clara-parabricks:4.3.1-1" in apptainer_cmd
    assert "pbrun" in apptainer_cmd and "fq2bam" in apptainer_cmd
    assert "--num-gpus" in apptainer_cmd and "2" in apptainer_cmd
    assert "Cohort_1" in apptainer_cmd

    docker_cmd = build_fq2bam_command(
        ParabricksConfig(enabled=True, runtime="docker", image="nvcr.io/nvidia/clara/clara-parabricks:4.3.1-1"),
        ref_fasta="/refs/hg38.fa",
        in_r1="/data/S1_1.fastq.gz",
        in_r2="/data/S1_2.fastq.gz",
        out_bam="/data/S1.sort.bam",
        sample_name="S1",
        project_name="P1",
        mount_dirs=["/data"],
        num_gpus=1,
    )
    assert docker_cmd[:4] == ["docker", "run", "--rm", "--gpus"]
    assert "count=1" in docker_cmd

    native_cmd = build_fq2bam_command(
        ParabricksConfig(enabled=True, runtime="native"),
        ref_fasta="/refs/hg38.fa",
        in_r1="/data/S1_1.fastq.gz",
        in_r2="/data/S1_2.fastq.gz",
        out_bam="/data/S1.sort.bam",
        sample_name="S1",
        project_name="P1",
    )
    assert native_cmd[:2] == ["pbrun", "fq2bam"]


def test_slurm_sbatch_generation_cpu_and_parabricks_gpu_and_injection_guards() -> None:
    from app.pipeline.parabricks import ParabricksConfig
    from app.pipeline.slurm_backend import (
        SlurmBackend,
        SlurmConfig,
        parse_step_marker,
        validate_slurm_job_id,
    )

    cfg = SlurmConfig(
        ssh_host="workstation.lab.local",
        ssh_user="mitogex",
        partition="cpu-short",
        gpu_partition="gpu-a100",
        account="bioinfo",
        storage_mode="shared",
        remote_workdir="/mnt/shared/mitogex",
        parabricks=ParabricksConfig(enabled=True, runtime="apptainer", num_gpus=2),
    )
    backend = SlurmBackend(cfg)

    gpu_params = PipelineParameters(
        mode="quick",
        compute_backend="slurm",
        accelerator="parabricks",
        slurm_cpus=16,
        slurm_memory_gb=64,
        slurm_num_gpus=2,
        slurm_time_limit="06:00:00",
    )
    gpu_plan = resolve_steps(gpu_params, "fastq", 4)
    assert "Parabricks" in gpu_plan[1]["tool"]
    assert "Parabricks" in gpu_plan[2]["tool"]

    gpu_script = backend.generate_sbatch_script(
        project_id="proj-gpu-1",
        project_name="GPU Cohort",
        input_type="fastq",
        params=gpu_params,
        step_plan=gpu_plan,
    )
    assert "#SBATCH --partition=gpu-a100" in gpu_script
    assert "#SBATCH --gres=gpu:2" in gpu_script
    assert "#SBATCH --cpus-per-task=16" in gpu_script
    assert "#SBATCH --mem=64G" in gpu_script
    assert "#SBATCH --account=bioinfo" in gpu_script
    assert "parabricks_fq2bam.sh" in gpu_script
    assert "[MITOGEX_STEP] variant_calling running" in gpu_script

    # CPU job must not request GPUs and uses CPU partition + align_rCRS.sh
    cpu_params = PipelineParameters(mode="quick", compute_backend="slurm", accelerator="cpu")
    cpu_script = backend.generate_sbatch_script(
        project_id="proj-cpu-1",
        project_name="CPU Cohort",
        input_type="fastq",
        params=cpu_params,
        step_plan=resolve_steps(cpu_params, "fastq", 4),
    )
    assert "#SBATCH --partition=cpu-short" in cpu_script
    assert "--gres=gpu" not in cpu_script
    assert "align_rCRS.sh" in cpu_script

    # Structured step marker parsing
    assert parse_step_marker("[MITOGEX_STEP] alignment running Running pbrun fq2bam") == (
        "alignment",
        "running",
        "Running pbrun fq2bam",
    )
    assert parse_step_marker("plain log line") is None

    # Injection guards
    assert validate_slurm_job_id("123456;cluster") == "123456"
    with pytest.raises(ValueError):
        validate_slurm_job_id("123; rm -rf /")


def test_orchestrator_mock_slurm_gpu_run_emits_parabricks_logs(tmp_path: Path) -> None:
    wm = WorkspaceManager(data_root=tmp_path / "data", mitogex_root=tmp_path / "repo")
    wm.prepare_job_workspace("proj-gpu-mock")
    uploads = wm.get_uploads_dir("proj-gpu-mock")
    (uploads / "GPU01_1.fastq.gz").write_bytes(b"r1")
    (uploads / "GPU01_2.fastq.gz").write_bytes(b"r2")

    orch = PipelineOrchestrator(wm, mode="mock", step_delay_seconds=0.0)
    logs: list[str] = []
    slurm_ids: list[str] = []

    result = orch.run_project(
        project_id="proj-gpu-mock",
        project_name="GPU Mock Run",
        input_type="auto",
        params=PipelineParameters(
            mode="quick",
            compute_backend="slurm",
            accelerator="parabricks",
            slurm_num_gpus=2,
        ),
        on_step_update=lambda *_: None,
        on_log=logs.append,
        on_slurm_job_id=slurm_ids.append,
    )
    assert result["status"] == "completed"
    assert result["compute_backend"] == "slurm"
    assert result["accelerator"] == "parabricks"
    assert len(slurm_ids) == 1 and slurm_ids[0].isdigit()
    assert any("pbrun fq2bam --num-gpus 2" in line for line in logs)
    assert any("[SLURM]" in line for line in logs)
