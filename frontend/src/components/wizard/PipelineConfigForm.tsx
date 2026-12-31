import React, { useMemo } from 'react';
import { AlertTriangle, Cpu, HelpCircle, Server, Sliders, Zap } from 'lucide-react';
import type { ComputeCapabilities, InputType, PipelineParameters } from '../../types/api';
import { resolvePipelinePlan } from '../../utils/pipelineDeps';

interface PipelineConfigFormProps {
  params: PipelineParameters;
  inputType: InputType;
  sampleCount: number;
  capabilities?: ComputeCapabilities | null;
  onChange: (next: PipelineParameters) => void;
}

const FlagTooltip: React.FC<{ flag: string; description: string }> = ({ flag, description }) => (
  <span
    title={`${flag}: ${description}`}
    style={{
      display: 'inline-flex',
      alignItems: 'center',
      gap: 4,
      fontSize: 12,
      color: 'var(--ink-subtle)',
      marginLeft: 6,
      fontWeight: 400,
    }}
  >
    <code style={{ fontFamily: 'var(--font-mono)', fontSize: 11 }}>{flag}</code>
    <HelpCircle size={12} aria-hidden="true" />
  </span>
);

export const PipelineConfigForm: React.FC<PipelineConfigFormProps> = ({
  params,
  inputType,
  sampleCount,
  capabilities,
  onChange,
}) => {
  const plan = useMemo(
    () => resolvePipelinePlan(params, inputType, sampleCount),
    [params, inputType, sampleCount],
  );

  const isBam = inputType === 'bam';
  const pbAvailable = capabilities ? capabilities.parabricks.available : true;
  const slurmOption = capabilities?.backends.find((b) => b.id === 'slurm');
  const slurmAvailable = slurmOption ? slurmOption.available : false;
  const maxGpus = capabilities?.parabricks.max_gpus ?? 4;

  const update = (patch: Partial<PipelineParameters>) => {
    onChange({ ...params, ...patch });
  };

  const selectAccelerator = (accelerator: 'cpu' | 'parabricks') => {
    const nextPatch: Partial<PipelineParameters> = { accelerator };
    if (accelerator === 'parabricks') {
      nextPatch.slurm_num_gpus = Math.max(1, params.slurm_num_gpus || capabilities?.parabricks.default_gpus || 1);
      if (params.compute_backend === 'slurm' && capabilities?.slurm.gpu_partition) {
        nextPatch.slurm_partition = capabilities.slurm.gpu_partition;
      }
    } else if (params.compute_backend === 'slurm' && capabilities?.slurm.default_partition) {
      nextPatch.slurm_partition = capabilities.slurm.default_partition;
    }
    update(nextPatch);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      {/* Compute & GPU Acceleration Selector (Available in BOTH Quick and Advanced Modes) */}
      <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <div className="panel-header" style={{ marginBottom: 0 }}>
          <div>
            <h4 className="panel-title">Compute Hardware &amp; Acceleration</h4>
            <div style={{ fontSize: 13, color: 'var(--ink-muted)', marginTop: 2 }}>
              Choose CPU standard or GPU-accelerated NVIDIA Clara Parabricks to speed up WGS/WES alignment.
            </div>
          </div>
          {capabilities?.parabricks.simulated && (
            <span className="sev-badge" data-severity="uncertain">
              <span>Simulated (mock mode)</span>
            </span>
          )}
        </div>

        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))',
            gap: 12,
          }}
          role="radiogroup"
          aria-label="Compute acceleration mode"
        >
          <label
            style={{
              display: 'flex',
              gap: 10,
              alignItems: 'flex-start',
              padding: 12,
              borderRadius: 8,
              border:
                params.accelerator === 'cpu'
                  ? '2px solid var(--brand-blue)'
                  : '1.5px solid var(--border-input)',
              background: params.accelerator === 'cpu' ? 'var(--surface-tint)' : '#FFFFFF',
              cursor: 'pointer',
            }}
          >
            <input
              type="radio"
              name="mitogex-accelerator"
              checked={params.accelerator === 'cpu'}
              onChange={() => selectAccelerator('cpu')}
              style={{ marginTop: 3 }}
            />
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 700 }}>
                <Cpu size={15} aria-hidden="true" />
                <span>CPU Standard</span>
              </div>
              <div style={{ fontSize: 12, color: 'var(--ink-muted)', marginTop: 3 }}>
                Runs BWA-MEM + Picard sorting on CPU cores. Works on any workstation or CPU partition.
              </div>
            </div>
          </label>

          <label
            style={{
              display: 'flex',
              gap: 10,
              alignItems: 'flex-start',
              padding: 12,
              borderRadius: 8,
              border:
                params.accelerator === 'parabricks'
                  ? '2px solid var(--brand-blue)'
                  : '1.5px solid var(--border-input)',
              background: params.accelerator === 'parabricks' ? 'var(--surface-tint)' : '#FFFFFF',
              opacity: pbAvailable ? 1 : 0.6,
              cursor: pbAvailable ? 'pointer' : 'not-allowed',
            }}
          >
            <input
              type="radio"
              name="mitogex-accelerator"
              disabled={!pbAvailable}
              checked={params.accelerator === 'parabricks'}
              onChange={() => selectAccelerator('parabricks')}
              style={{ marginTop: 3 }}
            />
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 700 }}>
                <Zap size={15} color="var(--brand-blue)" aria-hidden="true" />
                <span>GPU Accelerated (NVIDIA Parabricks)</span>
              </div>
              <div style={{ fontSize: 12, color: 'var(--ink-muted)', marginTop: 3 }}>
                {pbAvailable
                  ? 'Hybrid GPU+CPU: pbrun fq2bam accelerates FASTQ alignment, sorting & indexing ~10–30× on GPU; Broad chrM WDL runs circular mtDNA calling.'
                  : capabilities?.parabricks.note || 'NVIDIA Parabricks is not configured on this server.'}
              </div>
            </div>
          </label>
        </div>

        {/* Compute Backend (Local Worker vs Slurm Workstation) + GPU count */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
            gap: 12,
          }}
        >
          <div>
            <label htmlFor="compute-backend-select" className="field-label">
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                <Server size={13} aria-hidden="true" />
                Execution Target
              </span>
            </label>
            <select
              id="compute-backend-select"
              className="select"
              style={{ width: '100%' }}
              value={params.compute_backend}
              onChange={(e) => {
                const nextBackend = e.target.value as 'local' | 'slurm';
                update({
                  compute_backend: nextBackend,
                  slurm_partition:
                    nextBackend === 'slurm'
                      ? params.accelerator === 'parabricks'
                        ? capabilities?.slurm.gpu_partition ?? 'gpu'
                        : capabilities?.slurm.default_partition ?? 'cpu'
                      : null,
                });
              }}
            >
              <option value="local">Local Worker</option>
              <option value="slurm" disabled={!slurmAvailable}>
                Slurm Workstation{slurmOption?.simulated ? ' (Simulated)' : ''}
                {!slurmAvailable ? ' — Not configured' : ''}
              </option>
            </select>
            {!slurmAvailable && slurmOption?.reason && (
              <div className="field-hint">{slurmOption.reason}</div>
            )}
          </div>

          {params.accelerator === 'parabricks' && !isBam && (
            <div>
              <label htmlFor="gpu-count-input" className="field-label">
                NVIDIA GPUs
                <FlagTooltip flag="--num-gpus / --gres=gpu" description="Number of GPUs assigned to pbrun fq2bam" />
              </label>
              <input
                id="gpu-count-input"
                type="number"
                className="input tabular"
                style={{ width: '100%' }}
                min={1}
                max={maxGpus}
                value={Math.max(1, params.slurm_num_gpus)}
                onChange={(e) =>
                  update({
                    slurm_num_gpus: Math.max(1, Math.min(maxGpus, Number(e.target.value) || 1)),
                  })
                }
              />
            </div>
          )}

          {params.compute_backend === 'slurm' && (
            <>
              <div>
                <label htmlFor="slurm-partition-input" className="field-label">
                  Slurm Partition
                  <FlagTooltip flag="--partition" description="Target Slurm queue/partition on workstation" />
                </label>
                <input
                  id="slurm-partition-input"
                  type="text"
                  className="input"
                  style={{ width: '100%' }}
                  value={
                    params.slurm_partition ??
                    (params.accelerator === 'parabricks'
                      ? capabilities?.slurm.gpu_partition ?? 'gpu'
                      : capabilities?.slurm.default_partition ?? 'cpu')
                  }
                  onChange={(e) => update({ slurm_partition: e.target.value })}
                />
              </div>
              <div>
                <label htmlFor="slurm-cpus-input" className="field-label">
                  Slurm CPUs
                  <FlagTooltip flag="--cpus-per-task" description="CPU cores requested on workstation node" />
                </label>
                <input
                  id="slurm-cpus-input"
                  type="number"
                  className="input tabular"
                  style={{ width: '100%' }}
                  min={1}
                  max={capabilities?.slurm.max_cpus ?? 64}
                  value={params.slurm_cpus}
                  onChange={(e) => update({ slurm_cpus: Math.max(1, Number(e.target.value) || 1) })}
                />
              </div>
              <div>
                <label htmlFor="slurm-mem-input" className="field-label">
                  Slurm Memory (GB)
                  <FlagTooltip flag="--mem" description="RAM allocated to the Slurm job" />
                </label>
                <input
                  id="slurm-mem-input"
                  type="number"
                  className="input tabular"
                  style={{ width: '100%' }}
                  min={4}
                  max={capabilities?.slurm.max_memory_gb ?? 256}
                  value={params.slurm_memory_gb}
                  onChange={(e) => update({ slurm_memory_gb: Math.max(4, Number(e.target.value) || 4) })}
                />
              </div>
              <div>
                <label htmlFor="slurm-time-input" className="field-label">
                  Walltime Limit
                  <FlagTooltip flag="--time" description="Slurm time limit (HH:MM:SS or D-HH:MM:SS)" />
                </label>
                <input
                  id="slurm-time-input"
                  type="text"
                  className="input tabular"
                  style={{ width: '100%' }}
                  value={params.slurm_time_limit}
                  onChange={(e) => update({ slurm_time_limit: e.target.value })}
                />
              </div>
            </>
          )}
        </div>
      </div>

      {/* Mode Switcher */}
      <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }} role="tablist" aria-label="Pipeline configuration mode">
        <button
          type="button"
          role="tab"
          aria-selected={params.mode === 'quick'}
          className={`pill-toggle${params.mode === 'quick' ? ' active' : ''}`}
          onClick={() => update({ mode: 'quick' })}
        >
          <Zap size={15} aria-hidden="true" />
          Quick Mode (Recommended defaults)
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={params.mode === 'advanced'}
          className={`pill-toggle${params.mode === 'advanced' ? ' active' : ''}`}
          onClick={() => update({ mode: 'advanced' })}
        >
          <Sliders size={15} aria-hidden="true" />
          Advanced Mode (Per-tool parameters)
        </button>
      </div>

      {/* Automatic dependency warnings */}
      {plan.warnings.length > 0 && (
        <div className="callout warning" role="status">
          <AlertTriangle size={18} aria-hidden="true" style={{ flexShrink: 0, marginTop: 1 }} />
          <div>
            <strong>Automatic pipeline dependency rules applied:</strong>
            <ul style={{ margin: '4px 0 0', paddingLeft: 18 }}>
              {plan.warnings.map((w, idx) => (
                <li key={idx}>{w}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {params.mode === 'quick' ? (
        <div className="panel" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: 16 }}>
          <div>
            <label htmlFor="quick-qc-tool" className="field-label">
              Quality Control Tool
            </label>
            <select
              id="quick-qc-tool"
              className="select"
              style={{ width: '100%' }}
              value={params.qc_tool}
              disabled={isBam}
              onChange={(e) => update({ qc_tool: e.target.value as 'fastp' | 'fastqc' })}
            >
              <option value="fastp">fastp (default — trimming &amp; QC)</option>
              <option value="fastqc">FastQC (read QC without trimming)</option>
            </select>
            <div className="field-hint">
              {isBam
                ? 'Disabled because BAM input skips read QC.'
                : 'Runs with MultiQC cohort aggregation.'}
            </div>
          </div>

          <div>
            <label htmlFor="quick-threads" className="field-label">
              CPU Threads
              <FlagTooltip flag="-w / -t / -nt" description="Applied to fastp, FastQC, BWA-MEM, and Qualimap 2" />
            </label>
            <input
              id="quick-threads"
              type="number"
              className="input tabular"
              style={{ width: '100%' }}
              min={1}
              max={64}
              value={params.threads}
              onChange={(e) =>
                update({ threads: Math.max(1, Math.min(64, Number(e.target.value) || 1)) })
              }
            />
            <div className="field-hint">Applied consistently across all multi-threaded stages.</div>
          </div>
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(310px, 1fr))', gap: 14 }}>
          {/* Stage 1: QC */}
          <fieldset className="panel" disabled={isBam} style={{ margin: 0 }}>
            <legend style={{ fontWeight: 700, padding: '0 6px' }}>
              1. Quality Control {isBam ? '(Skipped for BAM)' : ''}
            </legend>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 500 }}>
                <input
                  type="checkbox"
                  checked={plan.effectiveParams.enable_fastp}
                  onChange={(e) =>
                    update({
                      enable_fastp: e.target.checked,
                      qc_tool: e.target.checked ? 'fastp' : params.qc_tool,
                    })
                  }
                />
                Enable fastp
              </label>

              {plan.effectiveParams.enable_fastp && (
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                  <div>
                    <label htmlFor="adv-fastp-q" className="field-label">
                      Phred quality
                      <FlagTooltip flag="-q" description="Minimum base quality phred score (0-40)" />
                    </label>
                    <input
                      id="adv-fastp-q"
                      type="number"
                      className="input tabular"
                      style={{ width: '100%' }}
                      min={0}
                      max={40}
                      value={params.fastp_quality_phred}
                      onChange={(e) => update({ fastp_quality_phred: Number(e.target.value) || 0 })}
                    />
                  </div>
                  <div>
                    <label htmlFor="adv-fastp-u" className="field-label">
                      Unqualified %
                      <FlagTooltip flag="-u" description="Maximum percent of unqualified bases allowed (0-100)" />
                    </label>
                    <input
                      id="adv-fastp-u"
                      type="number"
                      className="input tabular"
                      style={{ width: '100%' }}
                      min={0}
                      max={100}
                      value={params.fastp_unqualified_percent_limit}
                      onChange={(e) =>
                        update({ fastp_unqualified_percent_limit: Number(e.target.value) || 0 })
                      }
                    />
                  </div>
                  <div>
                    <label htmlFor="adv-fastp-w" className="field-label">
                      fastp threads
                      <FlagTooltip flag="-w" description="Worker thread count for fastp" />
                    </label>
                    <input
                      id="adv-fastp-w"
                      type="number"
                      className="input tabular"
                      style={{ width: '100%' }}
                      min={1}
                      max={64}
                      value={params.fastp_threads}
                      onChange={(e) => update({ fastp_threads: Number(e.target.value) || 1 })}
                    />
                  </div>
                  <div>
                    <label htmlFor="adv-fastp-l" className="field-label">
                      Min length
                      <FlagTooltip flag="-l" description="Minimum read length required after trimming" />
                    </label>
                    <input
                      id="adv-fastp-l"
                      type="number"
                      className="input tabular"
                      style={{ width: '100%' }}
                      min={1}
                      max={500}
                      value={params.fastp_length_required}
                      onChange={(e) => update({ fastp_length_required: Number(e.target.value) || 1 })}
                    />
                  </div>
                </div>
              )}

              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 500 }}>
                <input
                  type="checkbox"
                  checked={plan.effectiveParams.enable_fastqc}
                  onChange={(e) =>
                    update({
                      enable_fastqc: e.target.checked,
                      qc_tool: e.target.checked && !params.enable_fastp ? 'fastqc' : params.qc_tool,
                    })
                  }
                />
                Enable FastQC
              </label>

              {plan.effectiveParams.enable_fastqc && (
                <div>
                  <label htmlFor="adv-fastqc-t" className="field-label">
                    FastQC threads
                    <FlagTooltip flag="-t" description="Number of concurrent files FastQC processes" />
                  </label>
                  <input
                    id="adv-fastqc-t"
                    type="number"
                    className="input tabular"
                    style={{ width: '100%' }}
                    min={1}
                    max={64}
                    value={params.fastqc_threads}
                    onChange={(e) => update({ fastqc_threads: Number(e.target.value) || 1 })}
                  />
                </div>
              )}
            </div>
          </fieldset>

          {/* Stage 2: Alignment */}
          <fieldset className="panel" disabled={isBam} style={{ margin: 0 }}>
            <legend style={{ fontWeight: 700, padding: '0 6px' }}>
              2. Alignment (BWA-MEM) {isBam ? '(Skipped for BAM)' : ''}
            </legend>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 500 }}>
                <input
                  type="checkbox"
                  checked={plan.effectiveParams.enable_bwa}
                  onChange={(e) => update({ enable_bwa: e.target.checked })}
                />
                Enable BWA-MEM alignment to GRCh38 (rCRS)
              </label>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                <div>
                  <label htmlFor="adv-bwa-t" className="field-label">
                    BWA threads
                    <FlagTooltip flag="-t" description="Number of BWA-MEM alignment threads" />
                  </label>
                  <input
                    id="adv-bwa-t"
                    type="number"
                    className="input tabular"
                    style={{ width: '100%' }}
                    min={1}
                    max={64}
                    value={params.bwa_threads}
                    onChange={(e) => update({ bwa_threads: Number(e.target.value) || 1 })}
                  />
                </div>
                <div>
                  <label htmlFor="adv-bwa-T" className="field-label">
                    Min score
                    <FlagTooltip flag="-T" description="Minimum alignment score to output" />
                  </label>
                  <input
                    id="adv-bwa-T"
                    type="number"
                    className="input tabular"
                    style={{ width: '100%' }}
                    min={1}
                    max={200}
                    value={params.bwa_min_score}
                    onChange={(e) => update({ bwa_min_score: Number(e.target.value) || 1 })}
                  />
                </div>
              </div>
            </div>
          </fieldset>

          {/* Stages 3 & 4: Sort + Alignment Quality */}
          <fieldset className="panel" style={{ margin: 0 }}>
            <legend style={{ fontWeight: 700, padding: '0 6px' }}>
              3–4. Sort, Mark Duplicates &amp; Alignment Quality
            </legend>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 500 }}>
                <input
                  type="checkbox"
                  checked={params.enable_sort_markdup}
                  onChange={(e) => update({ enable_sort_markdup: e.target.checked })}
                />
                Sort, add read groups &amp; index (Picard / samtools)
              </label>
              <div>
                <label htmlFor="adv-gatk-mem" className="field-label">
                  GATK / Picard JVM memory (GB)
                  <FlagTooltip flag="-Xmx<N>g" description="Maximum Java heap allocated to Picard & GATK" />
                </label>
                <input
                  id="adv-gatk-mem"
                  type="number"
                  className="input tabular"
                  style={{ width: '100%' }}
                  min={2}
                  max={128}
                  value={params.gatk_memory_gb}
                  onChange={(e) => update({ gatk_memory_gb: Number(e.target.value) || 2 })}
                />
              </div>

              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 500 }}>
                <input
                  type="checkbox"
                  checked={params.enable_qualimap}
                  onChange={(e) => update({ enable_qualimap: e.target.checked })}
                />
                Enable Qualimap 2 BAM QC
              </label>
              {params.enable_qualimap && (
                <div>
                  <label htmlFor="adv-qualimap-nt" className="field-label">
                    Qualimap threads
                    <FlagTooltip flag="-nt" description="Number of Qualimap 2 processing threads" />
                  </label>
                  <input
                    id="adv-qualimap-nt"
                    type="number"
                    className="input tabular"
                    style={{ width: '100%' }}
                    min={1}
                    max={64}
                    value={params.qualimap_threads}
                    onChange={(e) => update({ qualimap_threads: Number(e.target.value) || 1 })}
                  />
                </div>
              )}
            </div>
          </fieldset>

          {/* Stages 5-9: Variant calling & downstream */}
          <fieldset className="panel" style={{ margin: 0 }}>
            <legend style={{ fontWeight: 700, padding: '0 6px' }}>
              5–9. Variant Calling &amp; Downstream Analysis
            </legend>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 9 }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 700 }}>
                <input
                  type="checkbox"
                  checked={params.enable_mutect2}
                  onChange={(e) => update({ enable_mutect2: e.target.checked })}
                />
                5. Variant calling — GATK Mutect2 (mtDNA mode)
              </label>

              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8,
                  paddingLeft: 18,
                  opacity: params.enable_mutect2 ? 1 : 0.55,
                }}
              >
                <input
                  type="checkbox"
                  disabled={!params.enable_mutect2}
                  checked={plan.effectiveParams.enable_mitimpact}
                  onChange={(e) => update({ enable_mitimpact: e.target.checked })}
                />
                6. Annotation — ANNOVAR &amp; MitImpact 3.1.3
              </label>

              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8,
                  paddingLeft: 18,
                  opacity: params.enable_mutect2 ? 1 : 0.55,
                }}
              >
                <input
                  type="checkbox"
                  disabled={!params.enable_mutect2}
                  checked={plan.effectiveParams.enable_haplogrep}
                  onChange={(e) => update({ enable_haplogrep: e.target.checked })}
                />
                7. Haplogroups — Haplogrep 3
              </label>

              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8,
                  paddingLeft: 32,
                  opacity: params.enable_mutect2 && plan.effectiveParams.enable_haplogrep ? 1 : 0.55,
                }}
              >
                <input
                  type="checkbox"
                  disabled={!params.enable_mutect2 || !plan.effectiveParams.enable_haplogrep}
                  checked={plan.effectiveParams.enable_phylogenetic}
                  onChange={(e) => update({ enable_phylogenetic: e.target.checked })}
                />
                8. Phylogenetic tree — IQ-TREE 2 (requires ≥3 samples)
              </label>

              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8,
                  paddingLeft: 18,
                  opacity: params.enable_mutect2 ? 1 : 0.55,
                }}
              >
                <input
                  type="checkbox"
                  disabled={!params.enable_mutect2}
                  checked={plan.effectiveParams.enable_haplocheck}
                  onChange={(e) => update({ enable_haplocheck: e.target.checked })}
                />
                9. Contamination — HaploCheck
              </label>
            </div>
          </fieldset>
        </div>
      )}

      {/* Explicit Step Execution Preview */}
      <div className="panel" style={{ background: 'var(--surface-muted)' }}>
        <h3 className="panel-title" style={{ marginBottom: 10 }}>
          Execution Plan (9 Route-Map Stops)
        </h3>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(230px, 1fr))',
            gap: 8,
          }}
        >
          {plan.steps.map((step) => (
            <div
              key={step.key}
              style={{
                background: '#FFFFFF',
                border: '1px solid var(--border-hairline)',
                borderRadius: 6,
                padding: '8px 10px',
                opacity: step.enabled ? 1 : 0.65,
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6 }}>
                <strong style={{ fontSize: 13 }}>
                  {step.order}. {step.label}
                </strong>
                <span className="sev-badge" data-severity={step.enabled ? 'benign' : 'na'}>
                  <span aria-hidden="true">{step.enabled ? '✓' : '—'}</span>
                  <span>{step.enabled ? 'Will run' : 'Skip'}</span>
                </span>
              </div>
              <div style={{ fontSize: 12, color: 'var(--ink-subtle)', marginTop: 3 }}>
                {step.enabled ? step.toolSummary : step.skipReason}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
