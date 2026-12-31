import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { Activity, Trash2 } from 'lucide-react';
import {
  deleteProject,
  fetchDemoProject,
  fetchProject,
  listProjects,
} from '../api/projects';
import { fetchCohortSummary, type ResultsScope } from '../api/results';
import { AppShell } from '../components/layout/AppShell';
import { EmptyState } from '../components/common/EmptyState';
import { RunMonitorPanel } from '../components/monitor/RunMonitorPanel';
import { AlignmentQualityTab } from '../components/results/AlignmentQualityTab';
import { HaplogroupsTab } from '../components/results/HaplogroupsTab';
import { OverviewTab } from '../components/results/OverviewTab';
import { PhylogeneticTreeTab } from '../components/results/PhylogeneticTreeTab';
import { ReadQualityTab } from '../components/results/ReadQualityTab';
import { ShareModal } from '../components/results/ShareModal';
import { VariantsTab } from '../components/results/VariantsTab';
import { useAuth } from '../context/AuthContext';
import type {
  CohortSummaryResponse,
  PipelineStep,
  ProjectDetail,
  ProjectStatus,
  ProjectSummary,
} from '../types/api';

type WorkspaceTab =
  | 'overview'
  | 'variants'
  | 'read-quality'
  | 'alignment-quality'
  | 'haplogroups'
  | 'tree'
  | 'monitor';

const VALID_TABS: readonly WorkspaceTab[] = [
  'overview',
  'variants',
  'read-quality',
  'alignment-quality',
  'haplogroups',
  'tree',
  'monitor',
];

export const WorkspacePage: React.FC = () => {
  const { projectId: routeProjectId } = useParams<{ projectId?: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const { user, refreshProfile } = useAuth();

  const rawTab = searchParams.get('tab') as WorkspaceTab | null;
  const activeTab: WorkspaceTab = rawTab && VALID_TABS.includes(rawTab) ? rawTab : 'variants';
  const querySample = searchParams.get('sample');

  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [project, setProject] = useState<ProjectDetail | null>(null);
  const [summary, setSummary] = useState<CohortSummaryResponse | null>(null);
  const [loadingProject, setLoadingProject] = useState(true);
  const [loadingSummary, setLoadingSummary] = useState(false);
  const [projectError, setProjectError] = useState<string | null>(null);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [shareOpen, setShareOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const setTab = useCallback(
    (tab: WorkspaceTab, sampleOverride?: string) => {
      const next = new URLSearchParams(searchParams);
      next.set('tab', tab);
      if (sampleOverride) next.set('sample', sampleOverride);
      setSearchParams(next, { replace: true });
    },
    [searchParams, setSearchParams],
  );

  // Load project list and active project
  useEffect(() => {
    let active = true;
    setLoadingProject(true);
    setProjectError(null);

    const load = async () => {
      try {
        let projectList: ProjectSummary[] = [];
        let targetProject: ProjectDetail | null = null;

        if (user) {
          const listRes = await listProjects();
          projectList = listRes.items ?? [];
          if (routeProjectId) {
            targetProject = await fetchProject(routeProjectId);
          } else if (projectList.length > 0) {
            targetProject = await fetchProject(projectList[0].id);
          } else {
            targetProject = await fetchDemoProject();
          }
        } else {
          if (routeProjectId) {
            targetProject = await fetchProject(routeProjectId);
          } else {
            targetProject = await fetchDemoProject();
          }
          if (targetProject) {
            projectList = [targetProject];
          }
        }

        if (!active) return;
        setProjects(projectList);
        setProject(targetProject);

        if (
          targetProject &&
          (targetProject.status === 'running' || targetProject.status === 'queued') &&
          !rawTab
        ) {
          const next = new URLSearchParams(searchParams);
          next.set('tab', 'monitor');
          setSearchParams(next, { replace: true });
        }
      } catch (err) {
        if (!active) return;
        setProjectError(
          err instanceof Error
            ? err.message
            : 'Unable to load project. Please check that the API server is running.',
        );
      } finally {
        if (active) setLoadingProject(false);
      }
    };

    void load();
    return () => {
      active = false;
    };
  }, [routeProjectId, user?.id]);

  // Load cohort summary whenever active project completes or changes
  const scope: ResultsScope | null = useMemo(
    () => (project ? { kind: 'project', projectId: project.id } : null),
    [project?.id],
  );

  const loadSummary = useCallback(async (projectScope: ResultsScope) => {
    setLoadingSummary(true);
    setSummaryError(null);
    try {
      const res = await fetchCohortSummary(projectScope);
      setSummary(res);
    } catch (err) {
      setSummary(null);
      setSummaryError(err instanceof Error ? err.message : 'Results are not available yet.');
    } finally {
      setLoadingSummary(false);
    }
  }, []);

  useEffect(() => {
    if (!scope || !project) return;
    if (project.status === 'draft' || project.status === 'created') {
      setSummary(null);
      setSummaryError('This project has not been run yet.');
      return;
    }
    void loadSummary(scope);
  }, [scope, project?.status, loadSummary]);

  const samples = useMemo(() => {
    if (summary && summary.samples.length > 0) {
      return summary.samples.map((s) => s.name);
    }
    return project?.samples ?? [];
  }, [summary, project?.samples]);

  const activeSample = useMemo(() => {
    if (querySample && samples.includes(querySample)) return querySample;
    return samples[0] ?? null;
  }, [querySample, samples]);

  const steps = project?.latest_run?.steps ?? project?.steps ?? null;

  const handleSelectProject = (nextId: string) => {
    navigate(`/projects/${encodeURIComponent(nextId)}`);
  };

  const handleSelectSample = (sample: string) => {
    const next = new URLSearchParams(searchParams);
    next.set('sample', sample);
    if (activeTab === 'overview' || activeTab === 'monitor') {
      next.set('tab', 'variants');
    }
    setSearchParams(next, { replace: true });
  };

  const handleMonitorStatusChange = useCallback(
    (nextStatus: ProjectStatus, nextSteps: PipelineStep[]) => {
      setProject((prev) => {
        if (!prev) return prev;
        const wasCompleted = prev.status === 'completed';
        if (!wasCompleted && nextStatus === 'completed' && scope) {
          void loadSummary(scope);
        }
        return {
          ...prev,
          status: nextStatus,
          steps: nextSteps,
          latest_run: prev.latest_run
            ? { ...prev.latest_run, status: nextStatus, steps: nextSteps }
            : prev.latest_run,
        };
      });
    },
    [scope, loadSummary],
  );

  const handleDeleteProject = async () => {
    if (!project || project.is_demo) return;
    const confirmed = window.confirm(
      `Delete project "${project.name}" and all uploaded files/results? This cannot be undone.`,
    );
    if (!confirmed) return;
    setDeleting(true);
    try {
      await deleteProject(project.id);
      await refreshProfile();
      navigate('/');
    } catch (err) {
      setProjectError(err instanceof Error ? err.message : 'Unable to delete project.');
    } finally {
      setDeleting(false);
    }
  };

  const canManageProject = Boolean(user && project && !project.is_demo);

  const headerTitle =
    (activeTab === 'variants' || activeTab === 'read-quality' || activeTab === 'alignment-quality') &&
    activeSample
      ? activeSample
      : project?.name ?? 'MitoGEx Workspace';

  return (
    <AppShell
      showGuestDemoBanner={Boolean(project?.is_demo)}
      projects={projects}
      activeProjectId={project?.id}
      activeProjectName={project?.name}
      activeProjectStatus={project?.status}
      onSelectProject={handleSelectProject}
      samples={samples}
      activeSample={activeSample ?? undefined}
      onSelectSample={handleSelectSample}
      steps={steps}
      onOpenMonitor={() => setTab('monitor')}
    >
      {loadingProject ? (
        <p style={{ color: 'var(--ink-muted)' }}>Loading MitoGEx workspace…</p>
      ) : projectError || !project || !scope ? (
        <EmptyState
          title="Unable to load project"
          description={projectError || 'No project found.'}
        />
      ) : (
        <div>
          <div className="page-header">
            <div>
              <h2 className="page-title">{headerTitle}</h2>
              <p className="page-subtitle">
                {project.name}
                {project.is_demo ? ' · Public Demo Cohort' : ''} · Reference GRCh38 (rCRS)
              </p>
            </div>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button
                type="button"
                className={`btn btn-sm${activeTab === 'monitor' ? ' btn-brand' : ''}`}
                onClick={() => setTab('monitor')}
              >
                <Activity size={14} aria-hidden="true" />
                Run monitor ({project.status})
              </button>
              {canManageProject && (
                <button
                  type="button"
                  className="btn btn-sm btn-danger"
                  disabled={deleting}
                  onClick={() => void handleDeleteProject()}
                >
                  <Trash2 size={14} aria-hidden="true" />
                  Delete project
                </button>
              )}
            </div>
          </div>

          {/* Report Tabs matching route-map.html */}
          <div className="tabs-bar" role="tablist" aria-label="Analysis report views">
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'overview'}
              className={`tab-btn${activeTab === 'overview' ? ' active' : ''}`}
              onClick={() => setTab('overview')}
            >
              Overview
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'variants'}
              className={`tab-btn${activeTab === 'variants' ? ' active' : ''}`}
              onClick={() => setTab('variants')}
            >
              Variants
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'read-quality'}
              className={`tab-btn${activeTab === 'read-quality' ? ' active' : ''}`}
              onClick={() => setTab('read-quality')}
            >
              Read quality
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'alignment-quality'}
              className={`tab-btn${activeTab === 'alignment-quality' ? ' active' : ''}`}
              onClick={() => setTab('alignment-quality')}
            >
              Alignment quality
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'haplogroups'}
              className={`tab-btn${activeTab === 'haplogroups' ? ' active' : ''}`}
              onClick={() => setTab('haplogroups')}
            >
              Haplogroups
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'tree'}
              className={`tab-btn${activeTab === 'tree' ? ' active' : ''}`}
              onClick={() => setTab('tree')}
            >
              Tree
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'monitor'}
              className={`tab-btn${activeTab === 'monitor' ? ' active' : ''}`}
              onClick={() => setTab('monitor')}
            >
              Run monitor
            </button>
          </div>

          {activeTab === 'overview' && (
            <OverviewTab
              scope={scope}
              summary={summary}
              loading={loadingSummary}
              error={summaryError}
              canShare={Boolean(user)}
              onOpenShare={() => setShareOpen(true)}
              onSelectSample={(sample) => setTab('variants', sample)}
            />
          )}

          {activeTab === 'variants' && <VariantsTab scope={scope} sampleName={activeSample} />}

          {activeTab === 'read-quality' && (
            <ReadQualityTab scope={scope} sampleName={activeSample} />
          )}

          {activeTab === 'alignment-quality' && (
            <AlignmentQualityTab scope={scope} sampleName={activeSample} />
          )}

          {activeTab === 'haplogroups' && <HaplogroupsTab scope={scope} />}

          {activeTab === 'tree' && <PhylogeneticTreeTab scope={scope} />}

          {activeTab === 'monitor' && (
            <RunMonitorPanel
              projectId={project.id}
              projectName={project.name}
              initialStatus={project.status}
              initialSteps={steps}
              computeBackend={project.latest_run?.compute_backend}
              accelerator={project.latest_run?.accelerator}
              slurmJobId={project.latest_run?.slurm_job_id}
              canCancel={canManageProject}
              onStatusChange={handleMonitorStatusChange}
            />
          )}

          {user && (
            <ShareModal
              open={shareOpen}
              onClose={() => setShareOpen(false)}
              projectId={project.id}
              projectName={project.name}
            />
          )}
        </div>
      )}
    </AppShell>
  );
};
