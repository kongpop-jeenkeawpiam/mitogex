import React, { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowUpDown, Download, FileSpreadsheet, Search } from 'lucide-react';
import {
  exportVariantsCsv,
  exportVariantsXlsx,
  fetchSampleVariants,
  type ResultsScope,
} from '../../api/results';
import type { VariantRecord, VariantsResponse } from '../../types/api';
import { formatHeteroplasmy } from '../../utils/format';
import { EmptyState } from '../common/EmptyState';
import { GenomeRouteMap } from './GenomeRouteMap';
import { VariantDetailDialog } from './VariantDetailDialog';

interface VariantsTabProps {
  scope: ResultsScope;
  sampleName: string | null;
}

type SortField = 'position' | 'gene' | 'heteroplasmy' | 'mitomap_disease' | 'vcf_filter';

export const VariantsTab: React.FC<VariantsTabProps> = ({ scope, sampleName }) => {
  const [data, setData] = useState<VariantsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [diseaseOnly, setDiseaseOnly] = useState(false);
  const [passOnly, setPassOnly] = useState(false);
  const [selectedGene, setSelectedGene] = useState('');
  const [sortBy, setSortBy] = useState<SortField>('position');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');

  const [selectedVariantId, setSelectedVariantId] = useState<string | null>(null);
  const [detailVariant, setDetailVariant] = useState<VariantRecord | null>(null);
  const [exporting, setExporting] = useState(false);

  const rowRefs = useRef<Record<string, HTMLTableRowElement | null>>({});

  useEffect(() => {
    if (!sampleName) {
      setData(null);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    setSelectedVariantId(null);
    setDetailVariant(null);

    fetchSampleVariants(scope, sampleName)
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Failed to load sample variants.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [scope.kind, scope.kind === 'project' ? scope.projectId : scope.token, sampleName]);

  const genes = useMemo(() => {
    const set = new Set<string>();
    (data?.variants ?? []).forEach((v) => {
      if (v.gene) set.add(v.gene);
    });
    return Array.from(set).sort();
  }, [data]);

  const filteredVariants = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = (data?.variants ?? []).filter((v) => {
      if (diseaseOnly && !v.has_disease_record) return false;
      if (passOnly && v.vcf_filter.toUpperCase() !== 'PASS') return false;
      if (selectedGene && v.gene !== selectedGene) return false;
      if (q) {
        const hay =
          `${v.position} ${v.ref}>${v.alt} ${v.gene} ${v.mitomap_disease} ${v.clinvar_disease} ${v.aa_change}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    return [...list].sort((a, b) => {
      let cmp = 0;
      if (sortBy === 'position') cmp = a.position - b.position;
      else if (sortBy === 'heteroplasmy') cmp = (a.heteroplasmy ?? -1) - (b.heteroplasmy ?? -1);
      else cmp = String(a[sortBy] ?? '').localeCompare(String(b[sortBy] ?? ''));
      return sortDir === 'asc' ? cmp : -cmp;
    });
  }, [data, search, diseaseOnly, passOnly, selectedGene, sortBy, sortDir]);

  const handleSort = (field: SortField) => {
    if (sortBy === field) {
      setSortDir((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(field);
      setSortDir(field === 'heteroplasmy' ? 'desc' : 'asc');
    }
  };

  const handleSelectFromTrack = (variant: VariantRecord) => {
    setSelectedVariantId(variant.id);
    const row = rowRefs.current[variant.id];
    if (row && typeof row.scrollIntoView === 'function') {
      row.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
    setDetailVariant(variant);
  };

  const handleExport = async (kind: 'csv' | 'xlsx') => {
    if (!sampleName) return;
    setExporting(true);
    try {
      if (kind === 'csv') await exportVariantsCsv(scope, sampleName);
      else await exportVariantsXlsx(scope, sampleName);
    } finally {
      setExporting(false);
    }
  };

  if (!sampleName) {
    return (
      <EmptyState
        title="No sample selected"
        description="Select a sample from the blue rail on the left to inspect its mitochondrial genome route map and variant table."
      />
    );
  }

  if (loading) {
    return <p style={{ color: 'var(--ink-muted)' }}>Loading variants for {sampleName}…</p>;
  }

  if (error) {
    return <EmptyState title="Variants unavailable" description={error} />;
  }

  if (!data || data.variants.length === 0) {
    return (
      <EmptyState
        title={`No variants reported for ${sampleName}`}
        description="Either variant calling / annotation was disabled for this run, or no mitochondrial variants were called."
      />
    );
  }

  return (
    <div>
      {/* 16,569 bp Interactive Genome Route Map */}
      <GenomeRouteMap
        variants={filteredVariants}
        genomeLength={data.genome_length || 16569}
        selectedVariantId={selectedVariantId}
        onSelectVariant={handleSelectFromTrack}
      />

      {/* Single Filter Bar matching route-map.html */}
      <div className="filter-bar" role="region" aria-label="Variant filters">
        <div className="search-input-wrap">
          <Search size={15} className="search-icon" aria-hidden="true" />
          <input
            type="search"
            className="input"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search position, gene or disease"
            aria-label="Search position, gene or disease"
          />
        </div>

        <button
          type="button"
          className={`pill-toggle${diseaseOnly ? ' active' : ''}`}
          aria-pressed={diseaseOnly}
          onClick={() => setDiseaseOnly((prev) => !prev)}
        >
          With disease record
        </button>

        <button
          type="button"
          className={`pill-toggle${passOnly ? ' active' : ''}`}
          aria-pressed={passOnly}
          onClick={() => setPassOnly((prev) => !prev)}
        >
          PASS only
        </button>

        <select
          className="select"
          value={selectedGene}
          onChange={(e) => setSelectedGene(e.target.value)}
          aria-label="Filter by mitochondrial gene"
        >
          <option value="">All genes ({genes.length})</option>
          {genes.map((g) => (
            <option key={g} value={g}>
              {g}
            </option>
          ))}
        </select>

        <div style={{ display: 'flex', gap: 6, marginLeft: 'auto' }}>
          <button
            type="button"
            className="btn"
            disabled={exporting}
            onClick={() => void handleExport('csv')}
          >
            <Download size={14} aria-hidden="true" />
            CSV
          </button>
          <button
            type="button"
            className="btn"
            disabled={exporting}
            onClick={() => void handleExport('xlsx')}
          >
            <FileSpreadsheet size={14} aria-hidden="true" />
            Excel
          </button>
        </div>
      </div>

      <div style={{ fontSize: 13, color: 'var(--ink-subtle)', marginBottom: 8 }} className="tabular">
        Showing <strong>{filteredVariants.length}</strong> of {data.total_count} variants for{' '}
        <strong>{sampleName}</strong>. Click any row to view full MitImpact predictors and PubMed
        references.
      </div>

      {filteredVariants.length === 0 ? (
        <EmptyState
          title="No variants match the active filters"
          description="Clear the search text or toggle off 'With disease record' / 'PASS only' to view all called variants."
          action={
            <button
              type="button"
              className="btn"
              onClick={() => {
                setSearch('');
                setDiseaseOnly(false);
                setPassOnly(false);
                setSelectedGene('');
              }}
            >
              Reset filters
            </button>
          }
        />
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>
                  <button type="button" className="sort-btn" onClick={() => handleSort('position')}>
                    Position <ArrowUpDown size={13} aria-hidden="true" />
                  </button>
                </th>
                <th>Change</th>
                <th>
                  <button type="button" className="sort-btn" onClick={() => handleSort('gene')}>
                    Gene <ArrowUpDown size={13} aria-hidden="true" />
                  </button>
                </th>
                <th>
                  <button
                    type="button"
                    className="sort-btn"
                    onClick={() => handleSort('heteroplasmy')}
                  >
                    Heteroplasmy <ArrowUpDown size={13} aria-hidden="true" />
                  </button>
                </th>
                <th>
                  <button
                    type="button"
                    className="sort-btn"
                    onClick={() => handleSort('mitomap_disease')}
                  >
                    MITOMAP disease <ArrowUpDown size={13} aria-hidden="true" />
                  </button>
                </th>
                <th>
                  <button
                    type="button"
                    className="sort-btn"
                    onClick={() => handleSort('vcf_filter')}
                  >
                    Filter <ArrowUpDown size={13} aria-hidden="true" />
                  </button>
                </th>
              </tr>
            </thead>
            <tbody>
              {filteredVariants.map((variant) => {
                const isSelected = variant.id === selectedVariantId;
                const heteroVal = variant.heteroplasmy ?? 0;
                const barWidthPx = variant.heteroplasmy !== null ? Math.max(2, Math.round(heteroVal * 70)) : 0;
                const diseaseText =
                  variant.has_disease_record && variant.mitomap_disease
                    ? variant.mitomap_disease
                    : '–';

                return (
                  <tr
                    key={variant.id}
                    ref={(el) => {
                      rowRefs.current[variant.id] = el;
                    }}
                    className={`clickable${variant.has_disease_record ? ' hot' : ''}${isSelected ? ' selected' : ''}`}
                    onClick={() => {
                      setSelectedVariantId(variant.id);
                      setDetailVariant(variant);
                    }}
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        setSelectedVariantId(variant.id);
                        setDetailVariant(variant);
                      }
                    }}
                  >
                    <td>{variant.position}</td>
                    <td>
                      {variant.ref}&thinsp;&rsaquo;&thinsp;{variant.alt}
                    </td>
                    <td>{variant.gene}</td>
                    <td>
                      <span className="hetero-cell">
                        <span className="hetero-bar-track" aria-hidden="true">
                          <span className="hetero-bar-fill" style={{ width: `${barWidthPx}px` }} />
                        </span>
                        <span>{formatHeteroplasmy(variant.heteroplasmy)}</span>
                      </span>
                    </td>
                    <td>
                      {variant.has_disease_record ? (
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                          <span className="sev-badge" data-severity="pathogenic">
                            <span aria-hidden="true">▲</span>
                            <span>Disease</span>
                          </span>
                          <span>{diseaseText}</span>
                        </span>
                      ) : (
                        '–'
                      )}
                    </td>
                    <td>{variant.vcf_filter}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <VariantDetailDialog variant={detailVariant} onClose={() => setDetailVariant(null)} />
    </div>
  );
};
