import React, { useEffect, useState } from 'react';
import { ExternalLink } from 'lucide-react';
import { buildReportFileUrl, fetchReportsManifest, type ResultsScope } from '../../api/results';
import type { ReportEntry, ReportsResponse } from '../../types/api';
import { EmptyState } from '../common/EmptyState';

interface AlignmentQualityTabProps {
  scope: ResultsScope;
  sampleName: string | null;
}

type AlignSubTab = 'sample_qualimap' | 'multi_sample_qualimap';

export const AlignmentQualityTab: React.FC<AlignmentQualityTabProps> = ({ scope, sampleName }) => {
  const [manifest, setManifest] = useState<ReportsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [subTab, setSubTab] = useState<AlignSubTab>('sample_qualimap');

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    fetchReportsManifest(scope, sampleName ?? undefined)
      .then((res) => {
        if (active) setManifest(res);
      })
      .catch((err) => {
        if (active) {
          setError(
            err instanceof Error ? err.message : 'Unable to fetch alignment quality manifest.',
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [scope.kind, scope.kind === 'project' ? scope.projectId : scope.token, sampleName]);

  const sampleEntry: ReportEntry | undefined =
    (sampleName ? manifest?.samples?.[sampleName]?.qualimap : undefined) ?? manifest?.qualimap;
  const multiEntry: ReportEntry | undefined =
    manifest?.cohort?.multi_sample_qualimap ?? manifest?.multi_sample_qualimap;

  if (loading) {
    return <p style={{ color: 'var(--ink-muted)' }}>Loading alignment quality reports…</p>;
  }

  if (error) {
    return <EmptyState title="Alignment quality reports unavailable" description={error} />;
  }

  const activeEntry = subTab === 'sample_qualimap' ? sampleEntry : multiEntry;
  const activeTarget = activeEntry?.url || activeEntry?.path || activeEntry?.relative_path || null;
  const iframeSrc =
    activeEntry?.available && activeTarget ? buildReportFileUrl(scope, activeTarget) : null;

  const fallbackReason =
    subTab === 'multi_sample_qualimap'
      ? 'Multi-Sample BAM QC (Qualimap multi-bamqc) requires at least 2 aligned samples in the cohort.'
      : 'Per-sample Qualimap 2 report is unavailable for this sample (Alignment Quality may have been disabled or has not completed).';

  return (
    <div>
      <div className="subtabs-bar" role="tablist" aria-label="Alignment quality report type">
        <button
          type="button"
          role="tab"
          aria-selected={subTab === 'sample_qualimap'}
          className={`pill-toggle${subTab === 'sample_qualimap' ? ' active' : ''}`}
          onClick={() => setSubTab('sample_qualimap')}
        >
          <span>{sampleName ? `Qualimap 2 (${sampleName})` : 'Sample Qualimap 2'}</span>
          {!sampleEntry?.available && (
            <span style={{ fontSize: 11, opacity: 0.75 }}>(unavailable)</span>
          )}
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={subTab === 'multi_sample_qualimap'}
          className={`pill-toggle${subTab === 'multi_sample_qualimap' ? ' active' : ''}`}
          onClick={() => setSubTab('multi_sample_qualimap')}
        >
          <span>Multi-Sample BAM QC</span>
          {!multiEntry?.available && (
            <span style={{ fontSize: 11, opacity: 0.75 }}>(requires ≥2 samples)</span>
          )}
        </button>

        {iframeSrc && (
          <a
            href={iframeSrc}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-sm"
            style={{ marginLeft: 'auto' }}
          >
            Open standalone
            <ExternalLink size={13} aria-hidden="true" />
          </a>
        )}
      </div>

      {iframeSrc ? (
        <iframe
          key={iframeSrc}
          title={
            subTab === 'sample_qualimap'
              ? `Qualimap 2 report for ${sampleName ?? 'sample'}`
              : 'Multi-Sample BAM QC report'
          }
          src={iframeSrc}
          sandbox="allow-scripts allow-same-origin"
          className="report-iframe-frame"
        />
      ) : (
        <EmptyState
          title={
            subTab === 'multi_sample_qualimap'
              ? 'Multi-Sample BAM QC unavailable'
              : 'Sample Qualimap 2 report unavailable'
          }
          description={activeEntry?.reason || fallbackReason}
        />
      )}
    </div>
  );
};
