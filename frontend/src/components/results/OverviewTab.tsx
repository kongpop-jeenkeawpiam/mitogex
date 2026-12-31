import React, { useMemo, useState } from 'react';
import {
  Archive,
  ArrowUpDown,
  Download,
  FileSpreadsheet,
  Search,
  Share2,
} from 'lucide-react';
import {
  exportOfflineBundle,
  exportVariantsCsv,
  exportVariantsXlsx,
  type ResultsScope,
} from '../../api/results';
import type { CohortSummaryResponse, SampleOverview } from '../../types/api';
import { formatPercent } from '../../utils/format';
import { EmptyState } from '../common/EmptyState';

interface OverviewTabProps {
  scope: ResultsScope;
  summary: CohortSummaryResponse | null;
  loading: boolean;
  error: string | null;
  canShare: boolean;
  onOpenShare?: () => void;
  onSelectSample: (sampleName: string) => void;
}

type SortKey = 'name' | 'haplogroup' | 'total_variants' | 'disease_variants' | 'pass_variants';

export const OverviewTab: React.FC<OverviewTabProps> = ({
  scope,
  summary,
  loading,
  error,
  canShare,
  onOpenShare,
  onSelectSample,
}) => {
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState<SortKey>('name');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');
  const [exporting, setExporting] = useState<string | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  const handleSort = (key: SortKey) => {
    if (sortBy === key) {
      setSortDir((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(key);
      setSortDir(key === 'name' || key === 'haplogroup' ? 'asc' : 'desc');
    }
  };

  const filteredSamples = useMemo(() => {
    if (!summary) return [];
    const q = search.trim().toLowerCase();
    const list = summary.samples.filter((s) => {
      if (!q) return true;
      return (
        s.name.toLowerCase().includes(q) ||
        (s.haplogroup ?? '').toLowerCase().includes(q) ||
        (s.contamination_status ?? '').toLowerCase().includes(q)
      );
    });
    return [...list].sort((a, b) => {
      const av = a[sortBy];
      const bv = b[sortBy];
      let cmp = 0;
      if (typeof av === 'number' && typeof bv === 'number') {
        cmp = av - bv;
      } else {
        cmp = String(av ?? '').localeCompare(String(bv ?? ''));
      }
      return sortDir === 'asc' ? cmp : -cmp;
    });
  }, [summary, search, sortBy, sortDir]);

  const runExport = async (kind: 'csv' | 'xlsx' | 'zip') => {
    setExporting(kind);
    setExportError(null);
    try {
      if (kind === 'csv') await exportVariantsCsv(scope);
      else if (kind === 'xlsx') await exportVariantsXlsx(scope);
      else await exportOfflineBundle(scope);
    } catch (err) {
      setExportError(err instanceof Error ? err.message : 'Export failed.');
    } finally {
      setExporting(null);
    }
  };

  if (loading) {
    return <p style={{ color: 'var(--ink-muted)' }}>Loading cohort summary…</p>;
  }

  if (error) {
    return <EmptyState title="Cohort summary unavailable" description={error} />;
  }

  if (!summary) {
    return (
      <EmptyState
        title="No analysis results yet"
        description="Launch the pipeline or wait for the current run to finish to inspect cohort summary metrics."
      />
    );
  }

  const renderContamination = (sample: SampleOverview) => {
    const raw = (sample.contamination_status ?? '').trim();
    if (!raw || raw === '—' || raw.toLowerCase() === 'n/a') {
      return <span style={{ color: 'var(--ink-subtle)' }}>Not reported</span>;
    }
    const lower = raw.toLowerCase();
    const isWarn = lower.includes('yes') || lower.includes('contaminat') || lower.includes('warn');
    return (
      <span className="sev-badge" data-severity={isWarn ? 'likely_pathogenic' : 'benign'}>
        <span aria-hidden="true">{isWarn ? '◆' : '✓'}</span>
        <span>{raw}</span>
      </span>
    );
  };

  return (
    <div>
      <div className="kpi-strip" role="region" aria-label="Cohort metrics">
        <div className="kpi-cell">
          <div className="kpi-label">Samples</div>
          <div className="kpi-value">{summary.sample_count}</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">Total variants</div>
          <div className="kpi-value">{summary.total_variants.toLocaleString()}</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">Disease-associated</div>
          <div className="kpi-value" style={{ color: summary.disease_associated_count > 0 ? 'var(--sev-pathogenic-ink)' : 'var(--ink-primary)' }}>
            {summary.disease_associated_count.toLocaleString()}
          </div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">Reference genome</div>
          <div className="kpi-value" style={{ fontSize: 20, paddingTop: 4 }}>
            {summary.reference || 'GRCh38 (rCRS)'}
          </div>
        </div>
      </div>

      {exportError && (
        <div className="callout error" role="alert" style={{ marginBottom: 14 }}>
          <span>{exportError}</span>
        </div>
      )}

      <div className="filter-bar">
        <div className="search-input-wrap">
          <Search size={15} className="search-icon" aria-hidden="true" />
          <input
            type="search"
            className="input"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search sample, haplogroup, or status"
            aria-label="Search cohort samples"
          />
        </div>

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginLeft: 'auto' }}>
          <button
            type="button"
            className="btn"
            disabled={exporting !== null}
            onClick={() => void runExport('csv')}
          >
            <Download size={15} aria-hidden="true" />
            {exporting === 'csv' ? 'Exporting…' : 'Export CSV'}
          </button>
          <button
            type="button"
            className="btn"
            disabled={exporting !== null}
            onClick={() => void runExport('xlsx')}
          >
            <FileSpreadsheet size={15} aria-hidden="true" />
            {exporting === 'xlsx' ? 'Exporting…' : 'Export Excel (.xlsx)'}
          </button>
          <button
            type="button"
            className="btn"
            disabled={exporting !== null}
            onClick={() => void runExport('zip')}
          >
            <Archive size={15} aria-hidden="true" />
            {exporting === 'zip' ? 'Packaging…' : 'Offline ZIP'}
          </button>
          {canShare && onOpenShare && (
            <button type="button" className="btn btn-primary" onClick={onOpenShare}>
              <Share2 size={15} aria-hidden="true" />
              Share online
            </button>
          )}
        </div>
      </div>

      {filteredSamples.length === 0 ? (
        <EmptyState
          title="No matching samples"
          description="Try clearing the search query to see all samples in this cohort."
        />
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>
                  <button type="button" className="sort-btn" onClick={() => handleSort('name')}>
                    Sample <ArrowUpDown size={13} aria-hidden="true" />
                  </button>
                </th>
                <th>
                  <button
                    type="button"
                    className="sort-btn"
                    onClick={() => handleSort('haplogroup')}
                  >
                    Haplogroup <ArrowUpDown size={13} aria-hidden="true" />
                  </button>
                </th>
                <th>Quality</th>
                <th>
                  <button
                    type="button"
                    className="sort-btn"
                    onClick={() => handleSort('total_variants')}
                  >
                    Total variants <ArrowUpDown size={13} aria-hidden="true" />
                  </button>
                </th>
                <th>
                  <button
                    type="button"
                    className="sort-btn"
                    onClick={() => handleSort('pass_variants')}
                  >
                    PASS <ArrowUpDown size={13} aria-hidden="true" />
                  </button>
                </th>
                <th>
                  <button
                    type="button"
                    className="sort-btn"
                    onClick={() => handleSort('disease_variants')}
                  >
                    Disease-associated <ArrowUpDown size={13} aria-hidden="true" />
                  </button>
                </th>
                <th>Contamination (HaploCheck)</th>
              </tr>
            </thead>
            <tbody>
              {filteredSamples.map((sample) => (
                <tr
                  key={sample.name}
                  className={`clickable${sample.disease_variants > 0 ? ' hot' : ''}`}
                  onClick={() => onSelectSample(sample.name)}
                >
                  <td>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onSelectSample(sample.name);
                      }}
                      style={{
                        background: 'none',
                        border: 'none',
                        padding: 0,
                        color: 'var(--brand-blue)',
                        fontWeight: 700,
                      }}
                    >
                      {sample.name}
                    </button>
                  </td>
                  <td>{sample.haplogroup || '—'}</td>
                  <td>
                    {sample.haplogroup_quality != null
                      ? formatPercent(
                          sample.haplogroup_quality <= 1
                            ? sample.haplogroup_quality * 100
                            : sample.haplogroup_quality,
                        )
                      : '—'}
                  </td>
                  <td>{sample.total_variants}</td>
                  <td>{sample.pass_variants}</td>
                  <td>
                    {sample.disease_variants > 0 ? (
                      <span className="sev-badge" data-severity="pathogenic">
                        <span aria-hidden="true">▲</span>
                        <span>{sample.disease_variants} disease</span>
                      </span>
                    ) : (
                      '0'
                    )}
                  </td>
                  <td>{renderContamination(sample)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
