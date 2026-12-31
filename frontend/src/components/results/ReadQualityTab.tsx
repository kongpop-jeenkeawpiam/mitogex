import React, { useEffect, useState } from 'react';
import { ExternalLink } from 'lucide-react';
import { buildReportFileUrl, fetchReportsManifest, type ResultsScope } from '../../api/results';
import type { ReportEntry, ReportsResponse } from '../../types/api';
import { EmptyState } from '../common/EmptyState';

interface ReadQualityTabProps {
  scope: ResultsScope;
  sampleName: string | null;
}

type ReadQcSubTab = 'multiqc' | 'fastp' | 'fastqc_forward' | 'fastqc_reverse';

export const ReadQualityTab: React.FC<ReadQualityTabProps> = ({ scope, sampleName }) => {
  const [manifest, setManifest] = useState<ReportsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [subTab, setSubTab] = useState<ReadQcSubTab>('multiqc');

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
          setError(err instanceof Error ? err.message : 'Unable to fetch read quality manifest.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [scope.kind, scope.kind === 'project' ? scope.projectId : scope.token, sampleName]);

  const sampleReports = sampleName ? manifest?.samples?.[sampleName] : undefined;

  const entries: Record<ReadQcSubTab, { label: string; entry?: ReportEntry; defaultReason: string }> = {
    multiqc: {
      label: 'MultiQC (Cohort)',
      entry: manifest?.cohort?.multiqc ?? manifest?.multiqc,
      defaultReason:
        'MultiQC report is unavailable for this project (BAM-only inputs skip read quality control, or the QC stage has not completed).',
    },
    fastp: {
      label: sampleName ? `fastp (${sampleName})` : 'fastp',
      entry: sampleReports?.fastp ?? manifest?.fastp,
      defaultReason:
        'fastp HTML report is unavailable for this sample (FastQC may have been selected instead, or input was BAM).',
    },
    fastqc_forward: {
      label: sampleName ? `FastQC Forward (${sampleName})` : 'FastQC Forward',
      entry: sampleReports?.fastqc_forward ?? manifest?.fastqc_forward,
      defaultReason:
        'FastQC Forward (R1) report is unavailable for this sample (fastp may have been selected instead, or input was BAM).',
    },
    fastqc_reverse: {
      label: sampleName ? `FastQC Reverse (${sampleName})` : 'FastQC Reverse',
      entry: sampleReports?.fastqc_reverse ?? manifest?.fastqc_reverse,
      defaultReason:
        'FastQC Reverse (R2) report is unavailable for this sample (fastp may have been selected instead, or input was BAM).',
    },
  };

  if (loading) {
    return <p style={{ color: 'var(--ink-muted)' }}>Loading read quality reports…</p>;
  }

  if (error) {
    return <EmptyState title="Read quality reports unavailable" description={error} />;
  }

  const current = entries[subTab];
  const entry = current.entry;
  const reportTarget = entry?.url || entry?.path || entry?.relative_path || null;
  const iframeSrc = entry?.available && reportTarget ? buildReportFileUrl(scope, reportTarget) : null;

  return (
    <div>
      <div className="subtabs-bar" role="tablist" aria-label="Read quality report type">
        {(Object.keys(entries) as ReadQcSubTab[]).map((key) => {
          const item = entries[key];
          const isAvail = Boolean(
            item.entry?.available && (item.entry.url || item.entry.path || item.entry.relative_path),
          );
          return (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={subTab === key}
              className={`pill-toggle${subTab === key ? ' active' : ''}`}
              onClick={() => setSubTab(key)}
            >
              <span>{item.label}</span>
              {!isAvail && (
                <span style={{ fontSize: 11, opacity: 0.75 }}>(unavailable)</span>
              )}
            </button>
          );
        })}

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
          title={current.label}
          src={iframeSrc}
          sandbox="allow-scripts allow-same-origin"
          className="report-iframe-frame"
        />
      ) : (
        <EmptyState
          title={`${current.label} not available`}
          description={entry?.reason || current.defaultReason}
        />
      )}
    </div>
  );
};
