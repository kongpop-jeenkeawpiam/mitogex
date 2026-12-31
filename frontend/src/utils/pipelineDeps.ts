import type { InputType, PipelineParameters, PipelineStep } from '../types/api';

export interface CanonicalStepDef {
  order: number;
  key: string;
  label: string;
  toolSummary: string;
}

export const CANONICAL_PIPELINE_STEPS: readonly CanonicalStepDef[] = [
  { order: 1, key: 'qc', label: 'Quality control', toolSummary: 'fastp / FastQC + MultiQC' },
  { order: 2, key: 'alignment', label: 'Alignment', toolSummary: 'BWA-MEM (GRCh38 rCRS)' },
  {
    order: 3,
    key: 'sort_markdup',
    label: 'Sort and mark duplicates',
    toolSummary: 'Picard + samtools index',
  },
  { order: 4, key: 'alignment_quality', label: 'Alignment quality', toolSummary: 'Qualimap 2' },
  {
    order: 5,
    key: 'variant_calling',
    label: 'Variant calling',
    toolSummary: 'GATK Mutect2 (mtDNA mode)',
  },
  { order: 6, key: 'annotation', label: 'Annotation', toolSummary: 'ANNOVAR + MitImpact 3.1.3' },
  { order: 7, key: 'haplogroups', label: 'Haplogroups', toolSummary: 'Haplogrep 3' },
  {
    order: 8,
    key: 'phylogenetic_tree',
    label: 'Phylogenetic tree',
    toolSummary: 'IQ-TREE 2 (requires >=3 samples)',
  },
  { order: 9, key: 'contamination', label: 'Contamination', toolSummary: 'HaploCheck' },
];

export const DEFAULT_PIPELINE_PARAMETERS: PipelineParameters = {
  mode: 'quick',
  qc_tool: 'fastp',
  threads: 4,
  enable_fastqc: false,
  fastqc_threads: 4,
  enable_fastp: true,
  fastp_threads: 4,
  fastp_quality_phred: 15,
  fastp_unqualified_percent_limit: 40,
  fastp_length_required: 15,
  enable_bwa: true,
  bwa_threads: 4,
  bwa_min_score: 30,
  enable_sort_markdup: true,
  gatk_memory_gb: 8,
  enable_qualimap: true,
  qualimap_threads: 4,
  enable_mutect2: true,
  enable_mitimpact: true,
  enable_haplogrep: true,
  enable_phylogenetic: true,
  enable_haplocheck: true,
  compute_backend: 'local',
  accelerator: 'cpu',
  slurm_partition: null,
  slurm_cpus: 8,
  slurm_memory_gb: 32,
  slurm_num_gpus: 1,
  slurm_time_limit: '12:00:00',
};

export interface StepPlanItem {
  order: number;
  key: string;
  label: string;
  toolSummary: string;
  enabled: boolean;
  skipReason: string | null;
}

export interface ResolvedPipelinePlan {
  effectiveParams: PipelineParameters;
  steps: StepPlanItem[];
  warnings: string[];
}

/**
 * Pure immutable dependency resolver for Quick and Advanced pipeline modes.
 * Mirrors backend `app.pipeline.definitions.resolve_steps` so the UI never claims
 * a setting is applied when dependencies or input type override it.
 */
export function resolvePipelinePlan(
  rawParams: PipelineParameters,
  inputType: InputType,
  sampleCount: number,
): ResolvedPipelinePlan {
  const warnings: string[] = [];
  const isBam = inputType === 'bam';

  // Normalize Quick Mode flags to match backend parameters cleanly
  const next: PipelineParameters = {
    ...rawParams,
    ...(rawParams.mode === 'quick'
      ? {
          enable_fastp: rawParams.qc_tool === 'fastp',
          enable_fastqc: rawParams.qc_tool === 'fastqc',
          fastp_threads: rawParams.threads,
          fastqc_threads: rawParams.threads,
          bwa_threads: rawParams.threads,
          qualimap_threads: rawParams.threads,
          enable_bwa: true,
          enable_sort_markdup: true,
          enable_qualimap: true,
          enable_mutect2: true,
          enable_mitimpact: true,
          enable_haplogrep: true,
          enable_phylogenetic: true,
          enable_haplocheck: true,
        }
      : {}),
  };

  if (isBam) {
    next.enable_fastp = false;
    next.enable_fastqc = false;
    next.enable_bwa = false;
    warnings.push(
      next.accelerator === 'parabricks'
        ? 'BAM input detected: Read QC and Alignment are skipped (NVIDIA Parabricks fq2bam applies to FASTQ inputs only).'
        : 'BAM input detected: Read Quality Control (fastp/FastQC) and BWA-MEM alignment are skipped.',
    );
  }

  if (!next.enable_mutect2) {
    if (next.enable_mitimpact || next.enable_haplogrep || next.enable_phylogenetic || next.enable_haplocheck) {
      warnings.push(
        'Variant calling (GATK Mutect2) is disabled: MitImpact annotation, Haplogrep 3, Phylogenetic Tree, and HaploCheck are automatically disabled.',
      );
    }
    next.enable_mitimpact = false;
    next.enable_haplogrep = false;
    next.enable_phylogenetic = false;
    next.enable_haplocheck = false;
  }

  if (!next.enable_haplogrep && next.enable_phylogenetic) {
    next.enable_phylogenetic = false;
    warnings.push('Haplogroups (Haplogrep 3) is disabled: Phylogenetic tree construction requires Haplogrep 3 FASTA output.');
  }

  if (sampleCount > 0 && sampleCount < 3 && next.enable_phylogenetic) {
    warnings.push(
      `Phylogenetic tree requires at least 3 samples (${sampleCount} detected); this stage will be skipped.`,
    );
  }

  if (sampleCount === 1 && next.enable_qualimap) {
    warnings.push('Single-sample cohort: per-sample Qualimap 2 will run, while Multi-Sample BAM QC requires >=2 samples.');
  }

  const qcEnabled = !isBam && (next.enable_fastp || next.enable_fastqc);
  const alignmentEnabled = !isBam && next.enable_bwa;
  const useParabricks = !isBam && alignmentEnabled && next.accelerator === 'parabricks';
  const phyloEnabled = next.enable_phylogenetic && (sampleCount === 0 || sampleCount >= 3);

  const steps: StepPlanItem[] = CANONICAL_PIPELINE_STEPS.map((def) => {
    switch (def.key) {
      case 'qc':
        return {
          ...def,
          enabled: qcEnabled,
          skipReason: isBam
            ? 'Skipped for BAM input'
            : !qcEnabled
              ? 'Disabled in configuration'
              : null,
        };
      case 'alignment':
        return {
          ...def,
          toolSummary: useParabricks
            ? `NVIDIA Parabricks fq2bam (${Math.max(1, next.slurm_num_gpus)} GPU)`
            : def.toolSummary,
          enabled: alignmentEnabled,
          skipReason: isBam
            ? 'Skipped for BAM input'
            : !alignmentEnabled
              ? 'Disabled in configuration'
              : null,
        };
      case 'sort_markdup':
        return {
          ...def,
          toolSummary: useParabricks
            ? 'Handled by NVIDIA Parabricks fq2bam (GPU sort/RG/index)'
            : def.toolSummary,
          enabled: next.enable_sort_markdup,
          skipReason: next.enable_sort_markdup ? null : 'Disabled in configuration',
        };
      case 'alignment_quality':
        return {
          ...def,
          enabled: next.enable_qualimap,
          skipReason: next.enable_qualimap ? null : 'Disabled in configuration',
        };
      case 'variant_calling':
        return {
          ...def,
          enabled: next.enable_mutect2,
          skipReason: next.enable_mutect2 ? null : 'Disabled in configuration',
        };
      case 'annotation':
        return {
          ...def,
          enabled: next.enable_mitimpact,
          skipReason: !next.enable_mutect2
            ? 'Requires Variant calling (Mutect2)'
            : !next.enable_mitimpact
              ? 'Disabled in configuration'
              : null,
        };
      case 'haplogroups':
        return {
          ...def,
          enabled: next.enable_haplogrep,
          skipReason: !next.enable_mutect2
            ? 'Requires Variant calling (Mutect2)'
            : !next.enable_haplogrep
              ? 'Disabled in configuration'
              : null,
        };
      case 'phylogenetic_tree':
        return {
          ...def,
          enabled: phyloEnabled,
          skipReason: !next.enable_mutect2
            ? 'Requires Variant calling (Mutect2)'
            : !next.enable_haplogrep
              ? 'Requires Haplogroups (Haplogrep 3)'
              : sampleCount > 0 && sampleCount < 3
                ? `Requires >=3 samples (${sampleCount} detected)`
                : !next.enable_phylogenetic
                  ? 'Disabled in configuration'
                  : null,
        };
      case 'contamination':
        return {
          ...def,
          enabled: next.enable_haplocheck,
          skipReason: !next.enable_mutect2
            ? 'Requires Variant calling (Mutect2)'
            : !next.enable_haplocheck
              ? 'Disabled in configuration'
              : null,
        };
      default:
        return { ...def, enabled: true, skipReason: null };
    }
  });

  return { effectiveParams: next, steps, warnings };
}

export function buildDefaultSteps(steps?: PipelineStep[] | null): PipelineStep[] {
  if (steps && steps.length > 0) {
    return [...steps].sort((a, b) => a.order - b.order);
  }
  return CANONICAL_PIPELINE_STEPS.map((s) => ({
    order: s.order,
    key: s.key,
    label: s.label,
    status: 'pending',
  }));
}
