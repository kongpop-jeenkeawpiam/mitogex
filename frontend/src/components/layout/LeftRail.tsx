import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { LogIn, LogOut, Plus, Shield, UserPlus, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import type { PipelineStep, ProjectSummary } from '../../types/api';
import { formatBytes } from '../../utils/format';
import { RouteMapStepper } from './RouteMapStepper';

export interface LeftRailProps {
  openMobile: boolean;
  onCloseMobile: () => void;
  readOnlyShare?: {
    projectName: string;
    token: string;
  };
  projects?: ProjectSummary[];
  activeProjectId?: string;
  activeProjectName?: string;
  activeProjectStatus?: string;
  onSelectProject?: (projectId: string) => void;
  samples?: string[];
  activeSample?: string;
  onSelectSample?: (sample: string) => void;
  steps?: PipelineStep[] | null;
  onOpenMonitor?: () => void;
}

export const LeftRail: React.FC<LeftRailProps> = ({
  openMobile,
  onCloseMobile,
  readOnlyShare,
  projects = [],
  activeProjectId,
  activeProjectName,
  activeProjectStatus,
  onSelectProject,
  samples = [],
  activeSample,
  onSelectSample,
  steps,
  onOpenMonitor,
}) => {
  const { user, quota, openAuthModal, signOut } = useAuth();
  const location = useLocation();

  const usedPct =
    quota && quota.quota_bytes > 0
      ? Math.min(100, Math.round((quota.used_bytes / quota.quota_bytes) * 100))
      : 0;

  return (
    <>
      <div
        className={`rail-backdrop${openMobile ? ' open' : ''}`}
        onClick={onCloseMobile}
        aria-hidden="true"
      />
      <nav
        className={`rail${openMobile ? ' open' : ''}`}
        aria-label="Primary MitoGEx navigation"
      >
        <div className="rail-brand">
          <Link to="/" className="rail-brand-link" onClick={onCloseMobile}>
            <img
              src="/images/mitogex-logo.png"
              alt="MitoGEx logo"
              className="rail-logo"
              width={30}
              height={30}
            />
            <h1 className="rail-title">MitoGEx</h1>
          </Link>
          <button
            type="button"
            className="rail-close-btn"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        {!readOnlyShare && (
          <Link
            to="/new"
            className="rail-cta"
            onClick={onCloseMobile}
            aria-current={location.pathname === '/new' ? 'page' : undefined}
          >
            <Plus size={16} aria-hidden="true" />
            New analysis
          </Link>
        )}

        {readOnlyShare ? (
          <div>
            <div className="rail-section-label">Shared report</div>
            <div
              style={{
                background: 'rgba(20, 36, 92, 0.34)',
                border: '1px solid rgba(255, 255, 255, 0.3)',
                borderRadius: 6,
                padding: '9px 11px',
                fontSize: 14,
                fontWeight: 700,
              }}
            >
              {readOnlyShare.projectName}
            </div>
          </div>
        ) : (
          projects.length > 0 && (
            <div>
              <label htmlFor="rail-project-switcher" className="rail-section-label">
                Project
              </label>
              <select
                id="rail-project-switcher"
                className="rail-select"
                value={activeProjectId ?? ''}
                onChange={(e) => {
                  onSelectProject?.(e.target.value);
                  onCloseMobile();
                }}
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.is_demo ? `${p.name} (Demo)` : p.name}
                  </option>
                ))}
              </select>
            </div>
          )
        )}

        {samples.length > 0 && (
          <div>
            <div className="rail-section-label">
              <span>Samples</span>
              <span className="tabular">{samples.length}</span>
            </div>
            <div className="rail-list" role="listbox" aria-label="Cohort samples">
              {samples.map((sample) => {
                const isActive = sample === activeSample;
                return (
                  <button
                    key={sample}
                    type="button"
                    role="option"
                    aria-selected={isActive}
                    className={`rail-item${isActive ? ' active' : ''}`}
                    onClick={() => {
                      onSelectSample?.(sample);
                      onCloseMobile();
                    }}
                  >
                    <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {sample}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {!readOnlyShare && steps && steps.length > 0 && (
          <div>
            <div className="rail-section-label">
              <span>
                {activeProjectStatus === 'running' || activeProjectStatus === 'queued'
                  ? `Running: ${activeProjectName ?? 'pipeline'}`
                  : `Pipeline: ${activeProjectStatus ?? 'ready'}`}
              </span>
            </div>
            <button
              type="button"
              className="rail-stepper-btn"
              onClick={() => {
                onOpenMonitor?.();
                onCloseMobile();
              }}
              aria-label="Open live pipeline run monitor and logs"
            >
              <RouteMapStepper steps={steps} orientation="vertical" variant="rail" />
            </button>
          </div>
        )}

        <div className="rail-footer">
          {user ? (
            <>
              <div>
                <div className="rail-user-name">{user.full_name}</div>
                <div className="rail-user-email" title={user.email}>
                  {user.email}
                </div>
              </div>

              {quota && (
                <div>
                  <div className="rail-quota-label">
                    <span>Storage</span>
                    <span>
                      {formatBytes(quota.used_bytes)} / {formatBytes(quota.quota_bytes)}
                    </span>
                  </div>
                  <div
                    className="rail-quota-track"
                    role="progressbar"
                    aria-valuenow={usedPct}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-label="Storage quota used"
                    style={{ marginTop: 4 }}
                  >
                    <div className="rail-quota-fill" style={{ width: `${usedPct}%` }} />
                  </div>
                </div>
              )}

              <div className="rail-footer-actions">
                {user.role === 'admin' && (
                  <Link
                    to="/admin"
                    className="rail-outline-btn"
                    onClick={onCloseMobile}
                  >
                    <Shield size={14} aria-hidden="true" />
                    Admin
                  </Link>
                )}
                <button
                  type="button"
                  className="rail-outline-btn"
                  onClick={() => {
                    void signOut();
                    onCloseMobile();
                  }}
                >
                  <LogOut size={14} aria-hidden="true" />
                  Sign out
                </button>
              </div>
            </>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              <div style={{ fontSize: 12, color: 'rgba(255,255,255,0.88)' }}>
                Guest session (public Demo Cohort)
              </div>
              <div className="rail-footer-actions">
                <button
                  type="button"
                  className="rail-outline-btn"
                  onClick={() => {
                    openAuthModal('login');
                    onCloseMobile();
                  }}
                >
                  <LogIn size={14} aria-hidden="true" />
                  Sign in
                </button>
                <button
                  type="button"
                  className="rail-outline-btn"
                  onClick={() => {
                    openAuthModal('register');
                    onCloseMobile();
                  }}
                >
                  <UserPlus size={14} aria-hidden="true" />
                  Register
                </button>
              </div>
            </div>
          )}
        </div>
      </nav>
    </>
  );
};
