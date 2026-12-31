import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, ArrowRight, CheckCircle2, Info, Play } from 'lucide-react';
import { fetchComputeCapabilities } from '../api/admin';
import { createProject, launchProjectRun } from '../api/projects';
import { AppShell } from '../components/layout/AppShell';
import { EmptyState } from '../components/common/EmptyState';
import { ChunkedUploader } from '../components/wizard/ChunkedUploader';
import { PipelineConfigForm } from '../components/wizard/PipelineConfigForm';
import { useAuth } from '../context/AuthContext';
import type {
  ComputeCapabilities,
  InputType,
  PipelineParameters,
  ProjectDetail,
  ProjectFilesResponse,
} from '../types/api';
import { DEFAULT_PIPELINE_PARAMETERS, resolvePipelinePlan } from '../utils/pipelineDeps';

export const NewAnalysisPage: React.FC = () => {
  const { user, openAuthModal, refreshProfile } = useAuth();
  const navigate = useNavigate();

  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [draftProject, setDraftProject] = useState<ProjectDetail | null>(null);
  const [filesInfo, setFilesInfo] = useState<ProjectFilesResponse | null>(null);
  const [params, setParams] = useState<PipelineParameters>(DEFAULT_PIPELINE_PARAMETERS);
  const [capabilities, setCapabilities] = useState<ComputeCapabilities | null>(null);

  const [creating, setCreating] = useState(false);
  const [launching, setLaunching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void fetchComputeCapabilities()
      .then((cap) => {
        if (!active) return;
        setCapabilities(cap);
        setParams((prev) => ({
          ...prev,
          compute_backend: cap.default_backend,
          slurm_partition:
            cap.default_backend === 'slurm' ? cap.slurm.default_partition : prev.slurm_partition,
          slurm_num_gpus: cap.parabricks.default_gpus,
          slurm_time_limit: cap.slurm.default_time_limit,
        }));
      })
      .catch(() => {
        // Non-fatal; form falls back to safe local CPU defaults
      });
    return () => {
      active = false;
    };
  }, []);

  const detectedInputType: InputType = filesInfo?.detected_input_type ?? 'auto';
  const sampleCount = filesInfo?.samples.length ?? 0;

  const resolvedPlan = useMemo(
    () => resolvePipelinePlan(params, detectedInputType, sampleCount),
    [params, detectedInputType, sampleCount],
  );

  const handleCreateDraft = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setCreating(true);
    setError(null);
    try {
      const created = await createProject({
        name: name.trim(),
        description: description.trim() || undefined,
        input_type: 'auto',
      });
      setDraftProject(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to create project.');
    } finally {
      setCreating(false);
    }
  };

  const handleLaunch = async () => {
    if (!draftProject) return;
    setLaunching(true);
    setError(null);
    try {
      await launchProjectRun(draftProject.id, resolvedPlan.effectiveParams);
      await refreshProfile();
      navigate(`/projects/${encodeURIComponent(draftProject.id)}?tab=monitor`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start pipeline run.');
      setLaunching(false);
    }
  };

  const hasValidFiles = Boolean(filesInfo && filesInfo.files.length > 0 && sampleCount > 0);
  const hasIncompletePairs = Boolean(filesInfo?.samples.some((s) => !s.complete));

  return (
    <AppShell>
      <div style={{ maxWidth: 980 }}>
        <div className="page-header">
          <div>
            <h2 className="page-title">New Mitochondrial DNA Analysis</h2>
            <p className="page-subtitle">
              Upload paired FASTQ or BAM files, configure Quick or Advanced parameters, and monitor
              the 9-stage route map in real time.
            </p>
          </div>
        </div>

        {!user ? (
          <EmptyState
            title="Sign in required to create a new analysis"
            description="Guests can freely inspect the public Demo Cohort. Create a free account or sign in to upload your own FASTQ/BAM sequencing files and run private mitochondrial analyses."
            action={
              <div style={{ display: 'flex', gap: 10 }}>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => openAuthModal('login')}
                >
                  Sign in
                </button>
                <button
                  type="button"
                  className="btn"
                  onClick={() => openAuthModal('register')}
                >
                  Create account
                </button>
              </div>
            }
          />
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 22 }}>
            {error && (
              <div className="callout error" role="alert">
                <AlertCircle size={18} aria-hidden="true" style={{ flexShrink: 0, marginTop: 1 }} />
                <span>{error}</span>
              </div>
            )}

            {/* Read-only Reference Notice */}
            <div className="callout" role="note">
              <Info size={18} color="var(--brand-blue)" aria-hidden="true" style={{ flexShrink: 0, marginTop: 1 }} />
              <div>
                <strong>Reference Genome: GRCh38 (rCRS, 16,569 bp)</strong> — Read-only standard
                human mitochondrial reference used across alignment, GATK Mutect2 mitochondrial
                mode, MitImpact 3.1.3 annotation, and Haplogrep 3 classification.
              </div>
            </div>

            {/* Step 1: Project Metadata */}
            <section className="panel" aria-label="Step 1: Project details">
              <div className="panel-header">
                <h3 className="panel-title">1. Project Details</h3>
                {draftProject && (
                  <span className="sev-badge" data-severity="benign">
                    <CheckCircle2 size={13} aria-hidden="true" />
                    <span>Draft created</span>
                  </span>
                )}
              </div>

              {!draftProject ? (
                <form
                  onSubmit={handleCreateDraft}
                  style={{ display: 'flex', flexDirection: 'column', gap: 14 }}
                >
                  <div>
                    <label htmlFor="new-project-name" className="field-label">
                      Project name
                    </label>
                    <input
                      id="new-project-name"
                      type="text"
                      className="input"
                      style={{ width: '100%' }}
                      required
                      minLength={2}
                      maxLength={100}
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      placeholder="e.g., Cohort-2 MELAS & LHON Screening"
                    />
                  </div>
                  <div>
                    <label htmlFor="new-project-desc" className="field-label">
                      Description (optional)
                    </label>
                    <textarea
                      id="new-project-desc"
                      className="textarea"
                      style={{ width: '100%', minHeight: 72 }}
                      value={description}
                      onChange={(e) => setDescription(e.target.value)}
                      placeholder="Sequencing protocol, tissue source, or cohort notes…"
                    />
                  </div>
                  <div>
                    <button type="submit" className="btn btn-primary" disabled={creating}>
                      {creating ? 'Creating project…' : 'Continue to file upload'}
                      <ArrowRight size={15} aria-hidden="true" />
                    </button>
                  </div>
                </form>
              ) : (
                <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
                  <div>
                    <strong>{draftProject.name}</strong>
                    {draftProject.description && (
                      <div style={{ fontSize: 13, color: 'var(--ink-muted)', marginTop: 2 }}>
                        {draftProject.description}
                      </div>
                    )}
                  </div>
                  <div style={{ fontSize: 12, color: 'var(--ink-subtle)' }}>
                    Project ID: <code>{draftProject.id}</code>
                  </div>
                </div>
              )}
            </section>

            {/* Step 2: Resumable Chunked File Uploader */}
            {draftProject && (
              <section className="panel" aria-label="Step 2: Upload sequencing files">
                <div className="panel-header">
                  <h3 className="panel-title">2. Upload Sequencing Files (FASTQ / BAM)</h3>
                </div>
                <ChunkedUploader
                  projectId={draftProject.id}
                  filesInfo={filesInfo}
                  onFilesUpdated={(info) => {
                    setFilesInfo(info);
                    void refreshProfile();
                  }}
                />
              </section>
            )}

            {/* Step 3: Pipeline Configuration */}
            {draftProject && (
              <section className="panel" aria-label="Step 3: Pipeline configuration">
                <div className="panel-header">
                  <h3 className="panel-title">3. Configure Pipeline Stages &amp; Parameters</h3>
                </div>
                <PipelineConfigForm
                  params={params}
                  inputType={detectedInputType}
                  sampleCount={sampleCount}
                  capabilities={capabilities}
                  onChange={setParams}
                />
              </section>
            )}

            {/* Launch Action Bar */}
            {draftProject && (
              <div
                className="panel"
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 14,
                  flexWrap: 'wrap',
                  background: 'var(--surface-tint)',
                }}
              >
                <div>
                  <strong>Ready to launch?</strong>
                  <div style={{ fontSize: 13, color: 'var(--ink-muted)' }}>
                    {!hasValidFiles
                      ? 'Upload at least one paired FASTQ sample or BAM file before launching.'
                      : hasIncompletePairs
                        ? 'Resolve unpaired FASTQ warnings above or proceed knowing unpaired files cannot align properly.'
                        : `${sampleCount} sample(s) ready · ${resolvedPlan.steps.filter((s) => s.enabled).length} of 9 stages enabled · ${params.accelerator === 'parabricks' ? 'GPU (Parabricks)' : 'CPU Standard'} on ${params.compute_backend === 'slurm' ? 'Slurm Workstation' : 'Local Worker'}.`}
                  </div>
                </div>

                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={!hasValidFiles || launching}
                  onClick={() => void handleLaunch()}
                >
                  <Play size={15} aria-hidden="true" />
                  {launching ? 'Launching pipeline…' : 'Launch analysis'}
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
};
