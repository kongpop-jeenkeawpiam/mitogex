import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Cpu,
  RefreshCw,
  Save,
  Server,
  Square,
  Trash2,
} from 'lucide-react';
import {
  fetchAdminCompute,
  fetchAdminJobs,
  fetchAdminStats,
  fetchAdminUsers,
  testAdminCompute,
  triggerRetentionCleanup,
  updateAdminUser,
} from '../api/admin';
import { cancelProjectRun } from '../api/projects';
import { AppShell } from '../components/layout/AppShell';
import { EmptyState } from '../components/common/EmptyState';
import { useAuth } from '../context/AuthContext';
import type {
  AdminComputeConfig,
  AdminComputeTestResult,
  AdminJobRow,
  AdminStats,
  AdminUserRow,
  UserRole,
} from '../types/api';
import { formatBytes, formatDateTime } from '../utils/format';

interface UserEditDraft {
  role: UserRole;
  is_active: boolean;
  quota_gb: number;
  max_concurrent_jobs: number;
}

const GB = 1024 * 1024 * 1024;

export const AdminPage: React.FC = () => {
  const { user } = useAuth();
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [compute, setCompute] = useState<AdminComputeConfig | null>(null);
  const [computeTest, setComputeTest] = useState<AdminComputeTestResult | null>(null);
  const [testingCompute, setTestingCompute] = useState(false);
  const [users, setUsers] = useState<AdminUserRow[]>([]);
  const [jobs, setJobs] = useState<AdminJobRow[]>([]);
  const [drafts, setDrafts] = useState<Record<string, UserEditDraft>>({});

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [savingUserId, setSavingUserId] = useState<string | null>(null);
  const [cleaning, setCleaning] = useState(false);

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [s, u, j, c] = await Promise.all([
        fetchAdminStats(),
        fetchAdminUsers(),
        fetchAdminJobs(),
        fetchAdminCompute().catch(() => null),
      ]);
      setStats(s);
      setUsers(u);
      setJobs(j);
      setCompute(c);
      const nextDrafts: Record<string, UserEditDraft> = {};
      u.forEach((row) => {
        nextDrafts[row.id] = {
          role: row.role,
          is_active: row.is_active,
          quota_gb: Math.max(1, Math.round(row.quota_bytes / GB)),
          max_concurrent_jobs: row.max_concurrent_jobs,
        };
      });
      setDrafts(nextDrafts);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load admin metrics.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user?.role === 'admin') {
      void loadAll();
    } else {
      setLoading(false);
    }
  }, [user?.role]);

  const handleSaveUser = async (userId: string) => {
    const draft = drafts[userId];
    if (!draft) return;
    setSavingUserId(userId);
    setError(null);
    setNotice(null);
    try {
      const updated = await updateAdminUser(userId, {
        role: draft.role,
        is_active: draft.is_active,
        quota_bytes: Math.max(1, draft.quota_gb) * GB,
        max_concurrent_jobs: Math.max(1, draft.max_concurrent_jobs),
      });
      setUsers((prev) => prev.map((u) => (u.id === userId ? { ...u, ...updated } : u)));
      setNotice(`Updated account settings for ${updated.email}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update user.');
    } finally {
      setSavingUserId(null);
    }
  };

  const handleCancelJob = async (projectId: string) => {
    setError(null);
    setNotice(null);
    try {
      await cancelProjectRun(projectId);
      setNotice(`Cancellation requested for project ${projectId}.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to cancel job.');
    }
  };

  const handleTestCompute = async () => {
    setTestingCompute(true);
    setError(null);
    try {
      const result = await testAdminCompute();
      setComputeTest(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to probe Slurm workstation.');
    } finally {
      setTestingCompute(false);
    }
  };

  const handleCleanup = async () => {
    setCleaning(true);
    setError(null);
    setNotice(null);
    try {
      const res = await triggerRetentionCleanup();
      setNotice(
        res.message ||
          `Retention cleanup removed ${res.deleted_projects} expired project(s) and reclaimed ${formatBytes(res.reclaimed_bytes)}.`,
      );
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Retention cleanup failed.');
    } finally {
      setCleaning(false);
    }
  };

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h2 className="page-title">Admin Console</h2>
          <p className="page-subtitle">
            Manage platform users, storage quotas, active pipeline runs, and retention cleanup.
          </p>
        </div>
        {user?.role === 'admin' && (
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button type="button" className="btn btn-sm" onClick={() => void loadAll()}>
              <RefreshCw size={14} aria-hidden="true" />
              Refresh
            </button>
            <button
              type="button"
              className="btn btn-sm btn-primary"
              disabled={cleaning}
              onClick={() => void handleCleanup()}
            >
              <Trash2 size={14} aria-hidden="true" />
              {cleaning ? 'Cleaning…' : 'Run retention cleanup'}
            </button>
          </div>
        )}
      </div>

      {user?.role !== 'admin' ? (
        <EmptyState
          title="Administrator privileges required"
          description="You must be signed in as an administrator to view platform metrics, modify user quotas, or manage background jobs."
        />
      ) : loading ? (
        <p style={{ color: 'var(--ink-muted)' }}>Loading platform metrics…</p>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 22 }}>
          {error && (
            <div className="callout error" role="alert">
              <AlertCircle size={18} aria-hidden="true" style={{ flexShrink: 0 }} />
              <span>{error}</span>
            </div>
          )}

          {notice && (
            <div className="callout success" role="status">
              <CheckCircle2 size={18} aria-hidden="true" style={{ flexShrink: 0 }} />
              <span>{notice}</span>
            </div>
          )}

          {stats && (
            <div className="kpi-strip" role="region" aria-label="Platform statistics">
              <div className="kpi-cell">
                <div className="kpi-label">Users</div>
                <div className="kpi-value">{stats.total_users}</div>
              </div>
              <div className="kpi-cell">
                <div className="kpi-label">Active / Queued Jobs</div>
                <div className="kpi-value">
                  {stats.active_jobs} / {stats.queued_jobs}
                </div>
              </div>
              <div className="kpi-cell">
                <div className="kpi-label">Total Projects</div>
                <div className="kpi-value">{stats.total_projects}</div>
              </div>
              <div className="kpi-cell">
                <div className="kpi-label">Storage Used</div>
                <div className="kpi-value">{formatBytes(stats.total_storage_bytes)}</div>
              </div>
              <div className="kpi-cell">
                <div className="kpi-label">Pipeline Mode</div>
                <div className="kpi-value" style={{ fontSize: 20, paddingTop: 4, textTransform: 'uppercase' }}>
                  {stats.pipeline_mode}
                </div>
              </div>
            </div>
          )}

          {/* Compute & Slurm / NVIDIA Parabricks Workstation Card */}
          {compute && (
            <section className="panel" aria-label="Slurm and NVIDIA Parabricks compute workstation">
              <div className="panel-header">
                <div>
                  <h3 className="panel-title" style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                    <Server size={16} aria-hidden="true" />
                    Slurm Workstation &amp; NVIDIA Parabricks GPU
                  </h3>
                  <div style={{ fontSize: 13, color: 'var(--ink-muted)', marginTop: 2 }}>
                    Default backend: <strong>{compute.default_backend}</strong> · Storage mode:{' '}
                    <strong>{compute.slurm_storage_mode}</strong> · Parabricks runtime:{' '}
                    <strong>{compute.parabricks_runtime}</strong>
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-sm btn-primary"
                  disabled={testingCompute}
                  onClick={() => void handleTestCompute()}
                >
                  <Cpu size={14} aria-hidden="true" />
                  {testingCompute ? 'Testing SSH / Slurm…' : 'Test workstation connection'}
                </button>
              </div>

              <div
                style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))',
                  gap: 10,
                  fontSize: 13,
                }}
              >
                <div>
                  <span style={{ color: 'var(--ink-subtle)' }}>Slurm SSH Target:</span>{' '}
                  <strong>
                    {compute.slurm_configured
                      ? `${compute.slurm_ssh_user}@${compute.slurm_ssh_host}:${compute.slurm_ssh_port}`
                      : 'Not configured'}
                  </strong>
                </div>
                <div>
                  <span style={{ color: 'var(--ink-subtle)' }}>Partitions (CPU / GPU):</span>{' '}
                  <strong>
                    {compute.slurm_partition} / {compute.slurm_gpu_partition}
                  </strong>
                </div>
                <div>
                  <span style={{ color: 'var(--ink-subtle)' }}>NVIDIA Parabricks:</span>{' '}
                  <strong>{compute.parabricks_enabled ? 'Enabled' : 'Disabled'}</strong>
                </div>
                <div>
                  <span style={{ color: 'var(--ink-subtle)' }}>Limits (CPU / RAM / GPU):</span>{' '}
                  <strong>
                    {compute.slurm_max_cpus} cores · {compute.slurm_max_memory_gb} GB ·{' '}
                    {compute.slurm_max_gpus} GPUs
                  </strong>
                </div>
              </div>

              {computeTest && (
                <div
                  className={`callout ${computeTest.reachable ? 'success' : 'warning'}`}
                  style={{ marginTop: 12 }}
                  role="status"
                >
                  <div>
                    <strong>{computeTest.message}</strong>
                    {computeTest.slurm_info && (
                      <div style={{ fontSize: 12, marginTop: 4 }}>
                        Slurm partitions: <code>{computeTest.slurm_info}</code>
                      </div>
                    )}
                    {computeTest.gpu_info && (
                      <div style={{ fontSize: 12, marginTop: 2 }}>
                        GPUs detected: <code>{computeTest.gpu_info}</code>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </section>
          )}

          {/* Users Management Table */}
          <section aria-label="Platform users">
            <h3 style={{ margin: '0 0 10px', fontSize: 18, fontWeight: 700 }}>
              Users &amp; Storage Quotas ({users.length})
            </h3>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>User</th>
                    <th>Used / Projects</th>
                    <th>Quota (GB)</th>
                    <th>Max jobs</th>
                    <th>Role</th>
                    <th>Active</th>
                    <th>Save</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((row) => {
                    const draft = drafts[row.id] ?? {
                      role: row.role,
                      is_active: row.is_active,
                      quota_gb: Math.max(1, Math.round(row.quota_bytes / GB)),
                      max_concurrent_jobs: row.max_concurrent_jobs,
                    };
                    return (
                      <tr key={row.id}>
                        <td>
                          <strong>{row.full_name}</strong>
                          <div style={{ fontSize: 12, color: 'var(--ink-subtle)' }}>{row.email}</div>
                        </td>
                        <td>
                          {formatBytes(row.used_bytes)} · {row.project_count} project(s)
                        </td>
                        <td>
                          <input
                            type="number"
                            className="input tabular"
                            style={{ width: 82 }}
                            min={1}
                            max={10000}
                            aria-label={`Quota in GB for ${row.email}`}
                            value={draft.quota_gb}
                            onChange={(e) =>
                              setDrafts((prev) => ({
                                ...prev,
                                [row.id]: { ...draft, quota_gb: Number(e.target.value) || 1 },
                              }))
                            }
                          />
                        </td>
                        <td>
                          <input
                            type="number"
                            className="input tabular"
                            style={{ width: 68 }}
                            min={1}
                            max={32}
                            aria-label={`Max concurrent jobs for ${row.email}`}
                            value={draft.max_concurrent_jobs}
                            onChange={(e) =>
                              setDrafts((prev) => ({
                                ...prev,
                                [row.id]: {
                                  ...draft,
                                  max_concurrent_jobs: Number(e.target.value) || 1,
                                },
                              }))
                            }
                          />
                        </td>
                        <td>
                          <select
                            className="select"
                            aria-label={`Role for ${row.email}`}
                            value={draft.role}
                            onChange={(e) =>
                              setDrafts((prev) => ({
                                ...prev,
                                [row.id]: { ...draft, role: e.target.value as UserRole },
                              }))
                            }
                          >
                            <option value="user">user</option>
                            <option value="admin">admin</option>
                          </select>
                        </td>
                        <td>
                          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                            <input
                              type="checkbox"
                              checked={draft.is_active}
                              onChange={(e) =>
                                setDrafts((prev) => ({
                                  ...prev,
                                  [row.id]: { ...draft, is_active: e.target.checked },
                                }))
                              }
                            />
                            <span>{draft.is_active ? 'Active' : 'Disabled'}</span>
                          </label>
                        </td>
                        <td>
                          <button
                            type="button"
                            className="btn btn-sm btn-primary"
                            disabled={savingUserId === row.id}
                            onClick={() => void handleSaveUser(row.id)}
                          >
                            <Save size={13} aria-hidden="true" />
                            {savingUserId === row.id ? 'Saving…' : 'Save'}
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>

          {/* Active & Recent Jobs */}
          <section aria-label="Platform pipeline jobs">
            <h3 style={{ margin: '0 0 10px', fontSize: 18, fontWeight: 700 }}>
              Active &amp; Recent Jobs ({jobs.length})
            </h3>
            {jobs.length === 0 ? (
              <EmptyState
                title="No jobs recorded"
                description="Pipeline jobs launched by platform users will appear here."
              />
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Project</th>
                      <th>Owner</th>
                      <th>Compute / GPU</th>
                      <th>Status</th>
                      <th>Current stage</th>
                      <th>Started</th>
                      <th>Finished</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {jobs.map((job) => {
                      const active = job.status === 'running' || job.status === 'queued';
                      return (
                        <tr key={job.run_id}>
                          <td>
                            <strong>{job.project_name}</strong>
                          </td>
                          <td>{job.owner_email || 'Demo'}</td>
                          <td>
                            <span className="sev-badge" data-severity={job.accelerator === 'parabricks' ? 'benign' : 'na'}>
                              <span>
                                {job.accelerator === 'parabricks' ? 'GPU · Parabricks' : 'CPU'}
                                {job.compute_backend === 'slurm'
                                  ? job.slurm_job_id
                                    ? ` · Slurm #${job.slurm_job_id}`
                                    : ' · Slurm'
                                  : ''}
                              </span>
                            </span>
                          </td>
                          <td>
                            <span
                              className="sev-badge"
                              data-severity={
                                job.status === 'completed'
                                  ? 'benign'
                                  : job.status === 'failed'
                                    ? 'pathogenic'
                                    : active
                                      ? 'uncertain'
                                      : 'na'
                              }
                            >
                              <span style={{ textTransform: 'capitalize' }}>{job.status}</span>
                            </span>
                          </td>
                          <td>{job.current_step || job.mode || '—'}</td>
                          <td>{formatDateTime(job.started_at)}</td>
                          <td>{formatDateTime(job.finished_at)}</td>
                          <td>
                            {active ? (
                              <button
                                type="button"
                                className="btn btn-sm btn-danger"
                                onClick={() => void handleCancelJob(job.project_id)}
                              >
                                <Square size={12} aria-hidden="true" />
                                Cancel
                              </button>
                            ) : (
                              '—'
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      )}
    </AppShell>
  );
};
