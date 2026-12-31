import React, { useEffect, useMemo, useState } from 'react';
import { Search } from 'lucide-react';
import { fetchHaplogroups, type ResultsScope } from '../../api/results';
import type { HaplogroupsResponse } from '../../types/api';
import { formatPercent } from '../../utils/format';
import { EmptyState } from '../common/EmptyState';

interface HaplogroupsTabProps {
  scope: ResultsScope;
}

const DOUGHNUT_PALETTE = [
  '#355BF1',
  '#0B8A6A',
  '#7A5AE0',
  '#E38B00',
  '#D6336C',
  '#14245C',
  '#0EA5E9',
  '#64748B',
  '#16A34A',
  '#EA580C',
];

function describeArcPath(
  cx: number,
  cy: number,
  outerR: number,
  innerR: number,
  startAngle: number,
  endAngle: number,
): string {
  // Full circle guard
  const span = Math.min(endAngle - startAngle, Math.PI * 1.9999);
  const end = startAngle + span;
  const largeArc = span > Math.PI ? 1 : 0;

  const ox1 = cx + outerR * Math.cos(startAngle);
  const oy1 = cy + outerR * Math.sin(startAngle);
  const ox2 = cx + outerR * Math.cos(end);
  const oy2 = cy + outerR * Math.sin(end);

  const ix1 = cx + innerR * Math.cos(end);
  const iy1 = cy + innerR * Math.sin(end);
  const ix2 = cx + innerR * Math.cos(startAngle);
  const iy2 = cy + innerR * Math.sin(startAngle);

  return [
    `M ${ox1.toFixed(2)} ${oy1.toFixed(2)}`,
    `A ${outerR} ${outerR} 0 ${largeArc} 1 ${ox2.toFixed(2)} ${oy2.toFixed(2)}`,
    `L ${ix1.toFixed(2)} ${iy1.toFixed(2)}`,
    `A ${innerR} ${innerR} 0 ${largeArc} 0 ${ix2.toFixed(2)} ${iy2.toFixed(2)}`,
    'Z',
  ].join(' ');
}

export const HaplogroupsTab: React.FC<HaplogroupsTabProps> = ({ scope }) => {
  const [data, setData] = useState<HaplogroupsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [viewMode, setViewMode] = useState<'summary' | 'samples'>('summary');
  const [chartMode, setChartMode] = useState<'clusters' | 'haplogroups'>('clusters');
  const [hoveredSlice, setHoveredSlice] = useState<string | null>(null);
  const [hoveredPop, setHoveredPop] = useState<string | null>(null);
  const [sampleSearch, setSampleSearch] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    fetchHaplogroups(scope)
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load haplogroup classification.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [scope.kind, scope.kind === 'project' ? scope.projectId : scope.token]);

  const slices = useMemo(() => {
    if (!data) return [];
    const items =
      chartMode === 'clusters'
        ? data.clusters.map((c) => ({ label: c.label, count: c.count, percentage: c.percentage }))
        : data.haplogroups.map((h) => ({ label: h.label, count: h.count, percentage: h.percentage }));
    const total = items.reduce((sum, i) => sum + i.count, 0) || 1;
    let cursor = -Math.PI / 2;
    return items.map((item, idx) => {
      const span = (item.count / total) * Math.PI * 2;
      const startAngle = cursor;
      const endAngle = cursor + span;
      cursor = endAngle;
      return {
        ...item,
        color: DOUGHNUT_PALETTE[idx % DOUGHNUT_PALETTE.length],
        path: describeArcPath(130, 130, 108, 62, startAngle, endAngle),
      };
    });
  }, [data, chartMode]);

  const activeSlice = useMemo(
    () => slices.find((s) => s.label === hoveredSlice) ?? null,
    [slices, hoveredSlice],
  );

  const filteredSamples = useMemo(() => {
    if (!data) return [];
    const q = sampleSearch.trim().toLowerCase();
    if (!q) return data.samples;
    return data.samples.filter((s) =>
      `${s.sample} ${s.haplogroup} ${s.missing_mutations} ${s.global_private_mutations}`
        .toLowerCase()
        .includes(q),
    );
  }, [data, sampleSearch]);

  if (loading) {
    return <p style={{ color: 'var(--ink-muted)' }}>Loading Haplogrep 3 classification…</p>;
  }

  if (error) {
    return <EmptyState title="Haplogroup data unavailable" description={error} />;
  }

  if (!data || data.samples.length === 0) {
    return (
      <EmptyState
        title="No haplogroup classifications available"
        description="Haplogrep 3 classification was either disabled for this run or has not completed yet."
      />
    );
  }

  return (
    <div>
      <div className="subtabs-bar" role="tablist" aria-label="Haplogroup view mode">
        <button
          type="button"
          role="tab"
          aria-selected={viewMode === 'summary'}
          className={`pill-toggle${viewMode === 'summary' ? ' active' : ''}`}
          onClick={() => setViewMode('summary')}
        >
          Summary &amp; Population Frequencies
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={viewMode === 'samples'}
          className={`pill-toggle${viewMode === 'samples' ? ' active' : ''}`}
          onClick={() => setViewMode('samples')}
        >
          Samples ({data.samples.length})
        </button>
      </div>

      {viewMode === 'summary' ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: 20 }}>
          {/* Interactive SVG Doughnut Chart */}
          <section className="panel" aria-label="Haplogroup distribution chart">
            <div className="panel-header">
              <h3 className="panel-title">Cohort Distribution</h3>
              <div style={{ display: 'flex', gap: 6 }}>
                <button
                  type="button"
                  className={`pill-toggle btn-sm${chartMode === 'clusters' ? ' active' : ''}`}
                  aria-pressed={chartMode === 'clusters'}
                  onClick={() => {
                    setChartMode('clusters');
                    setHoveredSlice(null);
                  }}
                >
                  Clusters
                </button>
                <button
                  type="button"
                  className={`pill-toggle btn-sm${chartMode === 'haplogroups' ? ' active' : ''}`}
                  aria-pressed={chartMode === 'haplogroups'}
                  onClick={() => {
                    setChartMode('haplogroups');
                    setHoveredSlice(null);
                  }}
                >
                  Haplogroups
                </button>
              </div>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: 20, flexWrap: 'wrap' }}>
              <svg
                width={260}
                height={260}
                viewBox="0 0 260 260"
                role="img"
                aria-label={`Doughnut chart of ${chartMode} across ${data.total_samples} samples`}
              >
                {slices.map((slice) => {
                  const isActive = slice.label === hoveredSlice;
                  return (
                    <path
                      key={slice.label}
                      d={slice.path}
                      fill={slice.color}
                      stroke="#FFFFFF"
                      strokeWidth={2}
                      opacity={hoveredSlice && !isActive ? 0.45 : 1}
                      style={{ cursor: 'pointer', transition: 'opacity 120ms ease' }}
                      onMouseEnter={() => setHoveredSlice(slice.label)}
                      onMouseLeave={() => setHoveredSlice(null)}
                      onClick={() =>
                        setHoveredSlice((prev) => (prev === slice.label ? null : slice.label))
                      }
                    >
                      <title>
                        {slice.label}: {slice.count} sample(s) ({formatPercent(slice.percentage)})
                      </title>
                    </path>
                  );
                })}
                <text
                  x={130}
                  y={124}
                  textAnchor="middle"
                  fontSize={24}
                  fontWeight={700}
                  fill="#14245C"
                >
                  {activeSlice ? activeSlice.label : data.total_samples}
                </text>
                <text
                  x={130}
                  y={146}
                  textAnchor="middle"
                  fontSize={13}
                  fill="#5A668A"
                >
                  {activeSlice
                    ? `${activeSlice.count} (${formatPercent(activeSlice.percentage)})`
                    : 'Total samples'}
                </text>
              </svg>

              <ul
                style={{
                  listStyle: 'none',
                  margin: 0,
                  padding: 0,
                  flex: 1,
                  minWidth: 160,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 6,
                }}
              >
                {slices.map((slice) => (
                  <li key={slice.label}>
                    <button
                      type="button"
                      onMouseEnter={() => setHoveredSlice(slice.label)}
                      onMouseLeave={() => setHoveredSlice(null)}
                      onClick={() =>
                        setHoveredSlice((prev) => (prev === slice.label ? null : slice.label))
                      }
                      style={{
                        width: '100%',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        gap: 8,
                        background:
                          hoveredSlice === slice.label ? 'var(--surface-tint)' : 'transparent',
                        border: 'none',
                        borderRadius: 4,
                        padding: '4px 6px',
                        textAlign: 'left',
                      }}
                    >
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
                        <span
                          aria-hidden="true"
                          style={{
                            width: 11,
                            height: 11,
                            borderRadius: 2,
                            background: slice.color,
                            display: 'inline-block',
                          }}
                        />
                        <strong style={{ fontSize: 14 }}>{slice.label}</strong>
                      </span>
                      <span className="tabular" style={{ fontSize: 13, color: 'var(--ink-muted)' }}>
                        {slice.count} ({formatPercent(slice.percentage)})
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          </section>

          {/* Cluster Population Frequency Table */}
          <section className="panel" aria-label="Cluster population frequencies">
            <div className="panel-header">
              <h3 className="panel-title">Cluster Population Frequencies (Phylotree)</h3>
            </div>
            <div
              aria-live="polite"
              style={{ fontSize: 13, color: 'var(--ink-muted)', marginBottom: 10, minHeight: 20 }}
            >
              {hoveredPop || 'Hover over any stacked population bar segment for exact percentage.'}
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Cluster</th>
                    <th>Samples</th>
                    <th>Global Population Distribution</th>
                  </tr>
                </thead>
                <tbody>
                  {data.clusters.map((cluster) => (
                    <tr key={cluster.label}>
                      <td>
                        <strong>{cluster.label}</strong>
                      </td>
                      <td>
                        {cluster.count} ({formatPercent(cluster.percentage)})
                      </td>
                      <td style={{ minWidth: 220 }}>
                        {cluster.populations && cluster.populations.length > 0 ? (
                          <div>
                            <div
                              style={{
                                display: 'flex',
                                height: 14,
                                width: '100%',
                                borderRadius: 4,
                                overflow: 'hidden',
                                border: '1px solid var(--border-hairline)',
                              }}
                            >
                              {cluster.populations.map((pop) => (
                                <div
                                  key={pop.id}
                                  title={`${cluster.label} — ${pop.label}: ${formatPercent(pop.frequency)}`}
                                  onMouseEnter={() =>
                                    setHoveredPop(
                                      `Cluster ${cluster.label} · ${pop.label}: ${formatPercent(pop.frequency)}`,
                                    )
                                  }
                                  onMouseLeave={() => setHoveredPop(null)}
                                  style={{
                                    width: `${Math.max(1, pop.frequency)}%`,
                                    background: pop.color || '#355BF1',
                                    height: '100%',
                                  }}
                                />
                              ))}
                            </div>
                            <div
                              style={{
                                display: 'flex',
                                flexWrap: 'wrap',
                                gap: '4px 10px',
                                marginTop: 5,
                                fontSize: 11,
                                color: 'var(--ink-muted)',
                              }}
                            >
                              {cluster.populations.slice(0, 4).map((pop) => (
                                <span key={pop.id} style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                                  <span
                                    aria-hidden="true"
                                    style={{
                                      width: 8,
                                      height: 8,
                                      borderRadius: 2,
                                      background: pop.color || '#355BF1',
                                      display: 'inline-block',
                                    }}
                                  />
                                  {pop.label} {formatPercent(pop.frequency)}
                                </span>
                              ))}
                            </div>
                          </div>
                        ) : (
                          <span style={{ color: 'var(--ink-subtle)' }}>No population reference data</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      ) : (
        <div>
          <div className="filter-bar">
            <div className="search-input-wrap">
              <Search size={15} className="search-icon" aria-hidden="true" />
              <input
                type="search"
                className="input"
                value={sampleSearch}
                onChange={(e) => setSampleSearch(e.target.value)}
                placeholder="Search sample, haplogroup, or mutations"
                aria-label="Search haplogroup samples"
              />
            </div>
          </div>

          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Sample</th>
                  <th>Haplogroup</th>
                  <th>Quality</th>
                  <th>Coverage range</th>
                  <th>Missing mutations</th>
                  <th>Global private mutations</th>
                </tr>
              </thead>
              <tbody>
                {filteredSamples.map((row) => {
                  const pct = Math.max(0, Math.min(100, row.quality_pct ?? (row.quality ? row.quality * 100 : 0)));
                  return (
                    <tr key={row.sample}>
                      <td>
                        <strong>{row.sample}</strong>
                      </td>
                      <td>
                        <strong>{row.haplogroup}</strong>
                      </td>
                      <td>
                        <span className="hetero-cell">
                          <span className="hetero-bar-track" aria-hidden="true">
                            <span
                              className="hetero-bar-fill"
                              style={{
                                width: `${pct}%`,
                                background: pct >= 85 ? '#0B8A6A' : pct >= 70 ? '#E38B00' : '#D6336C',
                              }}
                            />
                          </span>
                          <span>{formatPercent(pct)}</span>
                        </span>
                      </td>
                      <td>{row.range || '1–16569'}</td>
                      <td style={{ maxWidth: 240, wordBreak: 'break-word' }}>
                        {row.missing_mutations || '—'}
                      </td>
                      <td style={{ maxWidth: 240, wordBreak: 'break-word' }}>
                        {row.global_private_mutations || '—'}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
