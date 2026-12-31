"""Canonical pipeline step definitions, parameter schemas, and dependency resolver."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

PIPELINE_STEPS: list[dict[str, Any]] = [
    {
        "order": 1,
        "key": "qc",
        "label": "Quality control",
        "tool": "FastQC / fastp + MultiQC",
        "description": "Assess read quality, trim adapters and low-quality bases, and aggregate MultiQC metrics.",
    },
    {
        "order": 2,
        "key": "alignment",
        "label": "Alignment",
        "tool": "BWA-MEM",
        "description": "Align paired-end sequencing reads to the GRCh38 (rCRS) human mitochondrial reference.",
    },
    {
        "order": 3,
        "key": "sort_markdup",
        "label": "Sort and mark duplicates",
        "tool": "Picard AddOrReplaceReadGroups + samtools index",
        "description": "Coordinate-sort alignments, attach read groups, and generate BAM indices.",
    },
    {
        "order": 4,
        "key": "alignment_quality",
        "label": "Alignment quality",
        "tool": "Qualimap 2 + Multi-Sample QC",
        "description": "Compute per-sample alignment coverage metrics and multi-sample BAM QC comparisons.",
    },
    {
        "order": 5,
        "key": "variant_calling",
        "label": "Variant calling",
        "tool": "GATK Mutect2 via Cromwell WDL",
        "description": "Run mitochondrial-mode variant calling using shifted and canonical rCRS references.",
    },
    {
        "order": 6,
        "key": "annotation",
        "label": "Annotation",
        "tool": "ANNOVAR + MitImpact 3.1.3 + heteroplasmy",
        "description": "Annotate mitochondrial variants with MitImpact 3.1.3 predictors, clinical records, and heteroplasmy.",
    },
    {
        "order": 7,
        "key": "haplogroups",
        "label": "Haplogroups",
        "tool": "Haplogrep 3",
        "description": "Classify mitochondrial haplogroups against Phylotree rCRS and export consensus FASTA sequences.",
    },
    {
        "order": 8,
        "key": "phylogenetic_tree",
        "label": "Phylogenetic tree",
        "tool": "IQ-TREE 2 + tree visualization",
        "description": "Reconstruct a maximum-likelihood mitochondrial phylogeny with ultrafast bootstrap support.",
    },
    {
        "order": 9,
        "key": "contamination",
        "label": "Contamination",
        "tool": "HaploCheck",
        "description": "Evaluate cross-sample mitochondrial contamination from heteroplasmic allele profiles.",
    },
]

STEP_KEYS: tuple[str, ...] = tuple(step["key"] for step in PIPELINE_STEPS)


class PipelineParameters(BaseModel):
    """Validated Quick and Advanced parameters for a MitoGEx pipeline run."""

    model_config = ConfigDict(extra="ignore")

    mode: Literal["quick", "advanced"] = "quick"
    qc_tool: Literal["fastp", "fastqc"] = "fastp"
    threads: int = Field(default=4, ge=1, le=64)

    enable_fastqc: bool = False
    fastqc_threads: int = Field(default=4, ge=1, le=64)

    enable_fastp: bool = True
    fastp_threads: int = Field(default=4, ge=1, le=64)
    fastp_quality_phred: int = Field(default=15, ge=0, le=40)
    fastp_unqualified_percent_limit: int = Field(default=40, ge=0, le=100)
    fastp_length_required: int = Field(default=15, ge=1, le=500)

    enable_bwa: bool = True
    bwa_threads: int = Field(default=4, ge=1, le=64)
    bwa_min_score: int = Field(default=30, ge=1, le=200)

    enable_sort_markdup: bool = True
    gatk_memory_gb: int = Field(default=8, ge=2, le=128)

    enable_qualimap: bool = True
    qualimap_threads: int = Field(default=4, ge=1, le=64)

    enable_mutect2: bool = True
    enable_mitimpact: bool = True
    enable_haplogrep: bool = True
    enable_phylogenetic: bool = True
    enable_haplocheck: bool = True

    # Compute & GPU Acceleration (User-selectable CPU vs NVIDIA Parabricks GPU + Slurm)
    compute_backend: Literal["local", "slurm"] = "local"
    accelerator: Literal["cpu", "parabricks"] = "cpu"
    slurm_partition: str | None = None
    slurm_cpus: int = Field(default=8, ge=1, le=128)
    slurm_memory_gb: int = Field(default=32, ge=4, le=512)
    slurm_num_gpus: int = Field(default=1, ge=0, le=8)
    slurm_time_limit: str = Field(
        default="12:00:00",
        pattern=r"^(?:\d{1,2}-)?\d{1,3}:\d{2}:\d{2}$",
    )

    def effective(self) -> PipelineParameters:
        """Return an immutable normalized copy with quick-mode defaults propagated."""
        updates: dict[str, Any] = {}
        fields_set = self.model_fields_set

        if self.mode == "quick":
            if "enable_fastp" not in fields_set and "enable_fastqc" not in fields_set:
                updates["enable_fastp"] = self.qc_tool == "fastp"
                updates["enable_fastqc"] = self.qc_tool == "fastqc"
            for thread_field in (
                "fastqc_threads",
                "fastp_threads",
                "bwa_threads",
                "qualimap_threads",
            ):
                if thread_field not in fields_set:
                    updates[thread_field] = self.threads

        if not updates:
            return self.model_copy(deep=True)
        return self.model_copy(update=updates, deep=True)


def _step_entry(
    base: dict[str, Any],
    *,
    enabled: bool,
    skip_reason: str | None = None,
    notice: str | None = None,
    tool_override: str | None = None,
) -> dict[str, Any]:
    item = deepcopy(base)
    if tool_override is not None:
        item["tool"] = tool_override
    item["enabled"] = enabled
    item["skip_reason"] = skip_reason
    item["notice"] = notice
    item["initial_status"] = "pending" if enabled else "skipped"
    return item


def resolve_steps(
    params: PipelineParameters,
    input_type: str,
    sample_count: int,
) -> list[dict[str, Any]]:
    """Resolve enabled/skipped states and notices for all 9 canonical steps.

    Enforces:
    - BAM inputs skip read-level QC (`qc`) and BWA alignment (`alignment`).
    - Fewer than 2 samples adds a multi-sample Qualimap notice on `alignment_quality`.
    - Fewer than 3 samples skips IQ-TREE 2 (`phylogenetic_tree`).
    - Disabling Mutect2 (`enable_mutect2=False`) cascades to disable `annotation`,
      `haplogroups`, `phylogenetic_tree`, and `contamination`.
    - Disabling Haplogrep 3 (`enable_haplogrep=False`) cascades to disable
      `phylogenetic_tree` (which requires consensus FASTA files).
    """
    eff = params.effective()
    normalized_input = (input_type or "fastq").strip().lower()
    is_bam = normalized_input == "bam"
    safe_count = max(0, int(sample_count))

    by_key = {step["key"]: step for step in PIPELINE_STEPS}
    resolved: list[dict[str, Any]] = []

    # 1. Quality control
    if is_bam:
        qc_enabled = False
        qc_reason: str | None = "Skipped for BAM input (read-level QC applies to FASTQ files only)."
        qc_tool_label = by_key["qc"]["tool"]
    elif not eff.enable_fastp and not eff.enable_fastqc:
        qc_enabled = False
        qc_reason = "Disabled in pipeline configuration (neither fastp nor FastQC is enabled)."
        qc_tool_label = by_key["qc"]["tool"]
    else:
        qc_enabled = True
        qc_reason = None
        if eff.enable_fastp and eff.enable_fastqc:
            qc_tool_label = "fastp + FastQC + MultiQC"
        elif eff.enable_fastp:
            qc_tool_label = "fastp + MultiQC"
        else:
            qc_tool_label = "FastQC + MultiQC"

    resolved.append(
        _step_entry(
            by_key["qc"],
            enabled=qc_enabled,
            skip_reason=qc_reason,
            tool_override=qc_tool_label,
        )
    )

    # 2. Alignment
    use_parabricks = eff.accelerator == "parabricks" and not is_bam and eff.enable_bwa
    if is_bam:
        align_enabled = False
        align_reason: str | None = (
            "Skipped for BAM input (reads are already aligned; Parabricks fq2bam applies to FASTQ only)."
            if eff.accelerator == "parabricks"
            else "Skipped for BAM input (reads are already aligned)."
        )
        align_tool_override: str | None = None
    elif not eff.enable_bwa:
        align_enabled = False
        align_reason = "Disabled in pipeline configuration."
        align_tool_override = None
    else:
        align_enabled = True
        align_reason = None
        align_tool_override = (
            "NVIDIA Parabricks (pbrun fq2bam · GPU)" if use_parabricks else None
        )

    resolved.append(
        _step_entry(
            by_key["alignment"],
            enabled=align_enabled,
            skip_reason=align_reason,
            tool_override=align_tool_override,
        )
    )

    # 3. Sort and mark duplicates
    if not eff.enable_sort_markdup:
        sort_enabled = False
        sort_reason: str | None = "Disabled in pipeline configuration."
        sort_tool_override: str | None = None
    else:
        sort_enabled = True
        sort_reason = None
        sort_tool_override = (
            "NVIDIA Parabricks (pbrun fq2bam · GPU sort/RG/index)" if use_parabricks else None
        )

    resolved.append(
        _step_entry(
            by_key["sort_markdup"],
            enabled=sort_enabled,
            skip_reason=sort_reason,
            tool_override=sort_tool_override,
        )
    )

    # 4. Alignment quality
    if not eff.enable_qualimap:
        qualimap_enabled = False
        qualimap_reason: str | None = "Disabled in pipeline configuration."
        qualimap_notice: str | None = None
    else:
        qualimap_enabled = True
        qualimap_reason = None
        if safe_count < 2:
            qualimap_notice = (
                "Fewer than 2 samples: per-sample Qualimap 2 will run, "
                "but Multi-Sample BAM QC requires at least 2 samples and will be skipped."
            )
        else:
            qualimap_notice = None

    resolved.append(
        _step_entry(
            by_key["alignment_quality"],
            enabled=qualimap_enabled,
            skip_reason=qualimap_reason,
            notice=qualimap_notice,
        )
    )

    # 5. Variant calling (GATK Mutect2)
    if not eff.enable_mutect2:
        mutect2_enabled = False
        mutect2_reason: str | None = (
            "Disabled in pipeline configuration; downstream annotation, haplogroups, "
            "phylogenetic tree, and contamination steps will also be skipped."
        )
        mutect2_notice: str | None = None
    else:
        mutect2_enabled = True
        mutect2_reason = None
        mutect2_notice = (
            "Hybrid GPU+CPU: circular chrM Mutect2 runs via Broad MitochondriaPipeline.wdl (--mitochondria-mode)."
            if use_parabricks
            else None
        )

    resolved.append(
        _step_entry(
            by_key["variant_calling"],
            enabled=mutect2_enabled,
            skip_reason=mutect2_reason,
            notice=mutect2_notice,
        )
    )

    # 6. Annotation (ANNOVAR + MitImpact 3.1.3)
    if not mutect2_enabled:
        ann_enabled = False
        ann_reason: str | None = "Requires Variant calling (GATK Mutect2) to be enabled."
    elif not eff.enable_mitimpact:
        ann_enabled = False
        ann_reason = "Disabled in pipeline configuration."
    else:
        ann_enabled = True
        ann_reason = None

    resolved.append(
        _step_entry(
            by_key["annotation"],
            enabled=ann_enabled,
            skip_reason=ann_reason,
        )
    )

    # 7. Haplogroups (Haplogrep 3)
    if not mutect2_enabled:
        hap_enabled = False
        hap_reason: str | None = "Requires Variant calling (GATK Mutect2) to be enabled."
    elif not eff.enable_haplogrep:
        hap_enabled = False
        hap_reason = "Disabled in pipeline configuration."
    else:
        hap_enabled = True
        hap_reason = None

    resolved.append(
        _step_entry(
            by_key["haplogroups"],
            enabled=hap_enabled,
            skip_reason=hap_reason,
        )
    )

    # 8. Phylogenetic tree (IQ-TREE 2)
    if not mutect2_enabled:
        tree_enabled = False
        tree_reason: str | None = "Requires Variant calling (GATK Mutect2) to be enabled."
    elif not hap_enabled:
        tree_enabled = False
        tree_reason = "Requires Haplogroups (Haplogrep 3 consensus FASTA) to be enabled."
    elif not eff.enable_phylogenetic:
        tree_enabled = False
        tree_reason = "Disabled in pipeline configuration."
    elif safe_count < 3:
        tree_enabled = False
        tree_reason = (
            f"Requires at least 3 samples for IQ-TREE 2 phylogenetic reconstruction "
            f"(found {safe_count})."
        )
    else:
        tree_enabled = True
        tree_reason = None

    resolved.append(
        _step_entry(
            by_key["phylogenetic_tree"],
            enabled=tree_enabled,
            skip_reason=tree_reason,
        )
    )

    # 9. Contamination (HaploCheck)
    if not mutect2_enabled:
        contam_enabled = False
        contam_reason: str | None = "Requires Variant calling (GATK Mutect2) to be enabled."
    elif not eff.enable_haplocheck:
        contam_enabled = False
        contam_reason = "Disabled in pipeline configuration."
    else:
        contam_enabled = True
        contam_reason = None

    resolved.append(
        _step_entry(
            by_key["contamination"],
            enabled=contam_enabled,
            skip_reason=contam_reason,
        )
    )

    return resolved
