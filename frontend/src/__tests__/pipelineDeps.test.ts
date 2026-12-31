import { describe, expect, it } from 'vitest';
import {
  DEFAULT_PIPELINE_PARAMETERS,
  resolvePipelinePlan,
} from '../utils/pipelineDeps';

describe('Pipeline dependency resolution', () => {
  it('skips QC and BWA alignment automatically for BAM inputs', () => {
    const plan = resolvePipelinePlan(DEFAULT_PIPELINE_PARAMETERS, 'bam', 4);
    expect(plan.effectiveParams.enable_fastp).toBe(false);
    expect(plan.effectiveParams.enable_fastqc).toBe(false);
    expect(plan.effectiveParams.enable_bwa).toBe(false);
    const qc = plan.steps.find((s) => s.key === 'qc');
    const align = plan.steps.find((s) => s.key === 'alignment');
    expect(qc?.enabled).toBe(false);
    expect(align?.enabled).toBe(false);
    expect(plan.warnings.some((w) => w.includes('BAM input'))).toBe(true);
  });

  it('cascades disabling Mutect2 to MitImpact, Haplogrep 3, Phylogenetic Tree, and HaploCheck', () => {
    const plan = resolvePipelinePlan(
      { ...DEFAULT_PIPELINE_PARAMETERS, mode: 'advanced', enable_mutect2: false },
      'fastq',
      6,
    );
    expect(plan.effectiveParams.enable_mitimpact).toBe(false);
    expect(plan.effectiveParams.enable_haplogrep).toBe(false);
    expect(plan.effectiveParams.enable_phylogenetic).toBe(false);
    expect(plan.effectiveParams.enable_haplocheck).toBe(false);
    for (const key of ['annotation', 'haplogroups', 'phylogenetic_tree', 'contamination']) {
      expect(plan.steps.find((s) => s.key === key)?.enabled).toBe(false);
    }
  });

  it('skips phylogenetic tree with explicit reason when fewer than 3 samples are present', () => {
    const plan = resolvePipelinePlan(DEFAULT_PIPELINE_PARAMETERS, 'fastq', 2);
    const phylo = plan.steps.find((s) => s.key === 'phylogenetic_tree');
    expect(phylo?.enabled).toBe(false);
    expect(phylo?.skipReason).toContain('>=3 samples');
  });

  it('synchronizes threads and QC tool selection in Quick Mode', () => {
    const plan = resolvePipelinePlan(
      { ...DEFAULT_PIPELINE_PARAMETERS, mode: 'quick', qc_tool: 'fastqc', threads: 12 },
      'fastq',
      5,
    );
    expect(plan.effectiveParams.enable_fastqc).toBe(true);
    expect(plan.effectiveParams.enable_fastp).toBe(false);
    expect(plan.effectiveParams.fastqc_threads).toBe(12);
    expect(plan.effectiveParams.bwa_threads).toBe(12);
    expect(plan.effectiveParams.qualimap_threads).toBe(12);
  });

  it('annotates alignment and sort steps as NVIDIA Parabricks GPU for FASTQ and warns for BAM', () => {
    const fastqPlan = resolvePipelinePlan(
      { ...DEFAULT_PIPELINE_PARAMETERS, accelerator: 'parabricks', slurm_num_gpus: 2 },
      'fastq',
      4,
    );
    expect(fastqPlan.steps.find((s) => s.key === 'alignment')?.toolSummary).toContain('Parabricks');
    expect(fastqPlan.steps.find((s) => s.key === 'sort_markdup')?.toolSummary).toContain('Parabricks');

    const bamPlan = resolvePipelinePlan(
      { ...DEFAULT_PIPELINE_PARAMETERS, accelerator: 'parabricks' },
      'bam',
      4,
    );
    expect(bamPlan.warnings.some((w) => w.includes('Parabricks fq2bam'))).toBe(true);
  });
});
