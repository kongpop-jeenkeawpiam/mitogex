import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle,
  Download,
  RefreshCw,
  Search,
  Square,
} from 'lucide-react';
import { getAccessToken } from '../../api/client';
import { cancelProjectRun, fetchProjectLogs, fetchProjectSteps } from '../../api/projects';
import type {
  AcceleratorMode,
  ComputeBackend,
  PipelineStep,
  ProjectStatus,
} from '../../types/api';
import { formatDateTime, formatDuration } from '../../utils/format';
import { buildDefaultSteps } from '../../utils/pipelineDeps';
import { triggerBlobDownload } from '../../utils/newick';
import { RouteMapStepper } from '../layout/RouteMapStepper';

interface RunMonitorPanelProps {
  projectId: string;
  projectName: string;
  initialStatus: ProjectStatus;
  initialSteps?: PipelineStep[] | null;
  computeBackend?: ComputeBackend;
  accelerator?: AcceleratorMode;
  slurmJobId?: string | null;
  canCancel: boolean;
  onStatusChange?: (status: ProjectStatus, steps: PipelineStep[]) => void;
}

export const RunMonitorPanel: React.FC<RunMonitorPanelProps> = ({
  projectId,
  projectName,
  initialStatus,
  initialSteps,
  computeBackend,
  accelerator,
  slurmJobId,
  canCancel,
  onStatusChange,
}) => {
  const [status, setStatus] = useState<ProjectStatus>(initialStatus);
  const [steps, setSteps] = useState<PipelineStep[]>(() => buildDefaultSteps(initialSteps));
  const [logs, setLogs] = useState<string[]>([]);
  const [logSearch, setLogSearch] = useState('');
  const [autoScroll, setAutoScroll] = useState(true);
  const [streamMode, setStreamMode] = useState<'sse' | 'polling' | 'idle'>('idle');
  const [cancelling, setCancelling] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const terminalRef = useRef<HTMLDivElement | null>(null);
  const statusRef = useRef(status);
  statusRef.current = status;

  const isActive = status === 'queued' || status === 'running';

  const loadSnapshot = async () => {
    try {
      const [stepsRes, logsRes] = await Promise.all([
        fetchProjectSteps(projectId),
        fetchProjectLogs(projectId, 0, 1000),
      ]);
      const nextSteps = buildDefaultSteps(stepsRes.steps);
      const nextStatus = (stepsRes.status ?? logsRes.status ?? statusRef.current) as ProjectStatus;
      setSteps(nextSteps);
      setStatus(nextStatus);
      setLogs(logsRes.lines ?? []);
      onStatusChange?.(nextStatus, nextSteps);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load pipeline run telemetry.');
    }
  };

  useEffect(() => {
    void loadSnapshot();
  }, [projectId]);

  // Connect to SSE stream (`GET /api/projects/{id}/logs/stream`) with auth header + automatic polling fallback
  useEffect(() => {
    if (!isActive) {
      setStreamMode('idle');
      return;
    }

    let stopped = false;
    let pollTimer: number | null = null;
    const abortController = new AbortController();

    const startPolling = () => {
      if (stopped) return;
      setStreamMode('polling');
      pollTimer = window.setInterval(() => {
        void loadSnapshot();
      }, 2500);
    };

    const connectSse = async () => {
      setStreamMode('sse');
      try {
        const headers = new Headers({ Accept: 'text/event-stream' });
        const token = getAccessToken();
        if (token) headers.set('Authorization', `Bearer ${token}`);

        const res = await fetch(`/api/projects/${encodeURIComponent(projectId)}/logs/stream`, {
          method: 'GET',
          headers,
          credentials: 'include',
          signal: abortController.signal,
        });

        if (!res.ok || !res.body) {
          startPolling();
          return;
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let currentEvent = 'message';

        while (!stopped) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const frames = buffer.split('\n\n');
          buffer = frames.pop() ?? '';

          for (const frame of frames) {
            const lines = frame.split('\n');
            let dataStr = '';
            currentEvent = 'message';
            for (const line of lines) {
              if (line.startsWith('event:')) {
                currentEvent = line.slice(6).trim();
              } else if (line.startsWith('data:')) {
                dataStr += (dataStr ? '\n' : '') + line.slice(5).trim();
              }
            }
            if (!dataStr) continue;
            try {
              const payload = JSON.parse(dataStr) as Record<string, unknown>;
              if (currentEvent === 'log') {
                const line = typeof payload.line === 'string' ? payload.line : dataStr;
                const lineNo = typeof payload.line_no === 'number' ? payload.line_no : null;
                setLogs((prev) => {
                  if (lineNo !== null && lineNo >= 1) {
                    if (lineNo <= prev.length) return prev;
                    const copy = [...prev];
                    copy[lineNo - 1] = line;
                    return copy;
                  }
                  return [...prev, line];
                });
              } else if (currentEvent === 'step') {
                if (Array.isArray(payload.steps)) {
                  const nextSteps = buildDefaultSteps(payload.steps as PipelineStep[]);
                  setSteps(nextSteps);
                  const nextStatus = (payload.status as ProjectStatus | undefined) ?? statusRef.current;
                  setStatus(nextStatus);
                  onStatusChange?.(nextStatus, nextSteps);
                } else if (typeof payload.key === 'string') {
                  setSteps((prev) => {
                    const updated = prev.map((s) =>
                      s.key === payload.key
                        ? {
                            ...s,
                            status: (payload.status as PipelineStep['status']) ?? s.status,
                            message: (payload.message as string | undefined) ?? s.message,
                          }
                        : s,
                    );
                    onStatusChange?.(statusRef.current, updated);
                    return updated;
                  });
                }
              } else if (currentEvent === 'done') {
                const finalStatus = (payload.status as ProjectStatus | undefined) ?? 'completed';
                setStatus(finalStatus);
                void loadSnapshot();
                stopped = true;
                break;
              }
            } catch {
              setLogs((prev) => [...prev, dataStr]);
            }
          }
        }
      } catch (err) {
        if (!stopped && !(err instanceof DOMException && err.name === 'AbortError')) {
          startPolling();
        }
      }
    };

    void connectSse();

    return () => {
      stopped = true;
      abortController.abort();
      if (pollTimer !== null) window.clearInterval(pollTimer);
    };
  }, [projectId, isActive]);

  useEffect(() => {
    if (autoScroll && terminalRef.current) {
      terminalRef.current.scrollTop = terminalRef.current.scrollHeight;
    }
  }, [logs, autoScroll]);

  const filteredLogs = useMemo(() => {
    const q = logSearch.trim().toLowerCase();
    if (!q) return logs.map((text, idx) => ({ num: idx + 1, text }));
    return logs
      .map((text, idx) => ({ num: idx + 1, text }))
      .filter((entry) => entry.text.toLowerCase().includes(q));
  }, [logs, logSearch]);

  const failedStep = useMemo(() => steps.find((s) => s.status === 'failed'), [steps]);

  const handleCancelRun = async () => {
    setCancelling(true);
    setError(null);
    try {
      const updated = await cancelProjectRun(projectId);
      setStatus(updated.status);
      const nextSteps = buildDefaultSteps(updated.steps);
      setSteps(nextSteps);
      onStatusChange?.(updated.status, nextSteps);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to cancel run.');
    } finally {
      setCancelling(false);
    }
  };

  const handleDownloadLog = () => {
    const blob = new Blob([logs.join('\n')], { type: 'text/plain;charset=utf-8' });
    const safeName = projectName.replace(/[^a-zA-Z0-9_-]+/g, '_');
    triggerBlobDownload(blob, `${safeName}_pipeline.log`);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      {error && (
        <div className="callout error" role="alert">
          <AlertCircle size={18} aria-hidden="true" style={{ flexShrink: 0 }} />
          <span>{error}</span>
        </div>
      )}

      {failedStep && (
        <div className="callout error" role="alert">
          <AlertCircle size={18} aria-hidden="true" style={{ flexShrink: 0, marginTop: 1 }} />
          <div>
            <strong>Pipeline failed at stop {failedStep.order}: {failedStep.label}</strong>
            <div>
              {failedStep.message || 'Inspect the live terminal log below for the exact tool stderr output.'}
            </div>
          </div>
        </div>
      )}

      {/* Horizontal Route-Map Progress */}
      <section className="panel" aria-label="Pipeline route map progress">
        <div className="panel-header">
          <div>
            <h3 className="panel-title">Pipeline Run Progress</h3>
            <div style={{ fontSize: 13, color: 'var(--ink-muted)', marginTop: 2, display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
              <span>
                Status: <strong style={{ textTransform: 'capitalize' }}>{status}</strong>
                {isActive && (
                  <span> · Live stream ({streamMode === 'sse' ? 'SSE connected' : 'polling fallback'})</span>
                )}
              </span>
              {accelerator && (
                <span className="sev-badge" data-severity={accelerator === 'parabricks' ? 'benign' : 'na'}>
                  <span>{accelerator === 'parabricks' ? 'GPU · NVIDIA Parabricks' : 'CPU Standard'}</span>
                </span>
              )}
              {computeBackend === 'slurm' && (
                <span className="sev-badge" data-severity="uncertain">
                  <span>{slurmJobId ? `Slurm #${slurmJobId}` : 'Slurm Workstation'}</span>
                </span>
              )}
            </div>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button type="button" className="btn btn-sm" onClick={() => void loadSnapshot()}>
              <RefreshCw size={14} aria-hidden="true" />
              Refresh
            </button>
            {canCancel && isActive && (
              <button
                type="button"
                className="btn btn-sm btn-danger"
                disabled={cancelling}
                onClick={() => void handleCancelRun()}
              >
                <Square size={13} aria-hidden="true" />
                {cancelling ? 'Cancelling…' : 'Cancel run'}
              </button>
            )}
          </div>
        </div>

        <RouteMapStepper steps={steps} orientation="horizontal" variant="light" />
      </section>

      {/* Per-step Timing & Status Table */}
      <section aria-label="Per-step timing and status">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Stage</th>
                <th>Status</th>
                <th>Started</th>
                <th>Duration</th>
                <th>Details</th>
              </tr>
            </thead>
            <tbody>
              {steps.map((step) => {
                const severity =
                  step.status === 'completed'
                    ? 'benign'
                    : step.status === 'failed'
                      ? 'pathogenic'
                      : step.status === 'running'
                        ? 'uncertain'
                        : 'na';
                return (
                  <tr key={step.key}>
                    <td>{step.order}</td>
                    <td>
                      <strong>{step.label}</strong>
                    </td>
                    <td>
                      <span className="sev-badge" data-severity={severity}>
                        <span aria-hidden="true">
                          {step.status === 'completed'
                            ? '✓'
                            : step.status === 'failed'
                              ? '▲'
                              : step.status === 'running'
                                ? '●'
                                : '—'}
                        </span>
                        <span style={{ textTransform: 'capitalize' }}>{step.status}</span>
                      </span>
                    </td>
                    <td>{formatDateTime(step.started_at)}</td>
                    <td>{formatDuration(step.started_at, step.finished_at)}</td>
                    <td style={{ color: 'var(--ink-muted)' }}>
                      {step.message || step.skip_reason || '—'}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* Live Streaming Terminal Log */}
      <section className="panel" aria-label="Pipeline execution log">
        <div className="panel-header">
          <h3 className="panel-title">Pipeline Execution Log ({logs.length} lines)</h3>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
            <div className="search-input-wrap" style={{ minWidth: 200, maxWidth: 260 }}>
              <Search size={14} className="search-icon" aria-hidden="true" />
              <input
                type="search"
                className="input"
                value={logSearch}
                onChange={(e) => setLogSearch(e.target.value)}
                placeholder="Filter log lines"
                aria-label="Filter pipeline log lines"
              />
            </div>

            <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 13 }}>
              <input
                type="checkbox"
                checked={autoScroll}
                onChange={(e) => setAutoScroll(e.target.checked)}
              />
              Auto-scroll
            </label>

            <button
              type="button"
              className="btn btn-sm"
              disabled={logs.length === 0}
              onClick={handleDownloadLog}
            >
              <Download size={14} aria-hidden="true" />
              Download log
            </button>
          </div>
        </div>

        <div
          ref={terminalRef}
          className="log-terminal"
          role="log"
          aria-live={isActive ? 'polite' : 'off'}
          aria-label="Streaming pipeline log output"
        >
          {filteredLogs.length === 0 ? (
            <span style={{ color: '#94a3b8' }}>
              {logs.length === 0
                ? 'No log lines recorded yet.'
                : 'No log lines match the current filter.'}
            </span>
          ) : (
            filteredLogs.map((entry) => (
              <div key={entry.num} className="log-line">
                <span className="log-line-num">{entry.num}</span>
                <span>{entry.text}</span>
              </div>
            ))
          )}
        </div>
      </section>
    </div>
  );
};
