import React, { useState } from 'react';
import { BookOpen, ExternalLink } from 'lucide-react';
import { fetchPubMedArticle } from '../../api/pubmed';
import type { PredictorCall, PubMedArticle, VariantRecord } from '../../types/api';
import { formatHeteroplasmy } from '../../utils/format';
import { Dialog } from '../common/Dialog';
import { SeverityBadge } from '../common/SeverityBadge';

interface VariantDetailDialogProps {
  variant: VariantRecord | null;
  onClose: () => void;
}

const PredictorGroupSection: React.FC<{
  title: string;
  entries: Record<string, PredictorCall> | undefined;
}> = ({ title, entries }) => {
  const list = Object.entries(entries ?? {});
  if (list.length === 0) return null;

  return (
    <div style={{ marginTop: 18 }}>
      <h4
        style={{
          margin: '0 0 8px',
          fontSize: 13,
          fontWeight: 700,
          textTransform: 'uppercase',
          letterSpacing: '0.05em',
          color: 'var(--ink-muted)',
        }}
      >
        {title}
      </h4>
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))',
          gap: 8,
        }}
      >
        {list.map(([name, call]) => (
          <div
            key={name}
            style={{
              border: '1px solid var(--border-hairline)',
              borderRadius: 6,
              padding: '8px 10px',
              display: 'flex',
              flexDirection: 'column',
              gap: 5,
              background: 'var(--surface)',
            }}
          >
            <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--ink-muted)' }}>{name}</div>
            <div>
              <SeverityBadge call={call} />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

export const VariantDetailDialog: React.FC<VariantDetailDialogProps> = ({ variant, onClose }) => {
  const [pubmedState, setPubmedState] = useState<
    Record<string, { loading: boolean; article?: PubMedArticle; error?: string }>
  >({});

  if (!variant) return null;

  const handleLoadPubMed = async (pmid: string) => {
    setPubmedState((prev) => ({ ...prev, [pmid]: { loading: true } }));
    try {
      const article = await fetchPubMedArticle(pmid);
      setPubmedState((prev) => ({ ...prev, [pmid]: { loading: false, article } }));
    } catch (err) {
      setPubmedState((prev) => ({
        ...prev,
        [pmid]: {
          loading: false,
          error: err instanceof Error ? err.message : 'Unable to fetch PubMed record.',
        },
      }));
    }
  };

  const displayVal = (val: string | undefined | null) => {
    if (!val || val === '.' || val === '-' || val === '–') return '—';
    return val;
  };

  return (
    <Dialog
      open={Boolean(variant)}
      onClose={onClose}
      size="wide"
      title={`m.${variant.position} ${variant.ref} › ${variant.alt} (${variant.gene})`}
      subtitle={`${variant.molecule_type || 'mtDNA'} · ${displayVal(variant.annotation)} · Filter: ${variant.vcf_filter}`}
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        {/* Variant core details */}
        <section aria-label="Variant information">
          <h3 style={{ margin: '0 0 10px', fontSize: 16, fontWeight: 700 }}>Variant Information</h3>
          <div className="table-wrap">
            <table className="data-table">
              <tbody>
                <tr>
                  <th style={{ width: '24%' }}>Position (rCRS)</th>
                  <td style={{ width: '26%' }}>
                    m.{variant.position}
                    {variant.end && variant.end !== variant.position ? `–${variant.end}` : ''}
                  </td>
                  <th style={{ width: '24%' }}>Nucleotide Change</th>
                  <td style={{ width: '26%' }}>
                    {variant.ref}&thinsp;&rsaquo;&thinsp;{variant.alt}
                  </td>
                </tr>
                <tr>
                  <th>Gene / Group</th>
                  <td>
                    {variant.gene} ({variant.gene_group})
                  </td>
                  <th>Molecule Type</th>
                  <td>{displayVal(variant.molecule_type)}</td>
                </tr>
                <tr>
                  <th>Amino Acid Change</th>
                  <td>{displayVal(variant.aa_change)}</td>
                  <th>Annotation</th>
                  <td>{displayVal(variant.annotation)}</td>
                </tr>
                <tr>
                  <th>Heteroplasmy</th>
                  <td>
                    <span className="hetero-cell">
                      <span className="hetero-bar-track">
                        <span
                          className="hetero-bar-fill"
                          style={{ width: `${Math.round((variant.heteroplasmy ?? 0) * 100)}%` }}
                        />
                      </span>
                      <strong>{formatHeteroplasmy(variant.heteroplasmy)}</strong>
                    </span>
                  </td>
                  <th>VCF Filter</th>
                  <td>
                    <span
                      className="sev-badge"
                      data-severity={variant.vcf_filter === 'PASS' ? 'benign' : 'likely_pathogenic'}
                    >
                      <span aria-hidden="true">{variant.vcf_filter === 'PASS' ? '✓' : '◆'}</span>
                      <span>{variant.vcf_filter}</span>
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        {/* Clinical & Population Databases */}
        <section aria-label="Clinical and population databases">
          <h3 style={{ margin: '0 0 10px', fontSize: 16, fontWeight: 700 }}>
            Clinical &amp; Population Databases
          </h3>
          <div className="table-wrap">
            <table className="data-table">
              <tbody>
                <tr>
                  <th style={{ width: '28%' }}>MITOMAP Disease</th>
                  <td>
                    {variant.has_disease_record ? (
                      <strong>{variant.mitomap_disease}</strong>
                    ) : (
                      displayVal(variant.mitomap_disease)
                    )}
                  </td>
                </tr>
                <tr>
                  <th>MITOMAP Status</th>
                  <td>{displayVal(variant.mitomap_status)}</td>
                </tr>
                <tr>
                  <th>ClinVar Significance / Disease</th>
                  <td>
                    {displayVal(variant.clinvar_sig)}
                    {variant.clinvar_disease && variant.clinvar_disease !== '.'
                      ? ` — ${variant.clinvar_disease}`
                      : ''}
                  </td>
                </tr>
                <tr>
                  <th>gnomAD AF (Hom / Het)</th>
                  <td>
                    {displayVal(variant.gnomad_af_hom)} / {displayVal(variant.gnomad_af_het)}
                  </td>
                </tr>
                <tr>
                  <th>HelixMTdb AF (Hom / Het)</th>
                  <td>
                    {displayVal(variant.helix_af_hom)} / {displayVal(variant.helix_af_het)}
                  </td>
                </tr>
                <tr>
                  <th>dbSNP ID</th>
                  <td>{displayVal(variant.dbsnp_id)}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        {/* Pathogenicity Predictors */}
        <section aria-label="Pathogenicity predictors">
          <h3 style={{ margin: '0 0 4px', fontSize: 16, fontWeight: 700 }}>
            In-Silico Predictors (MitImpact 3.1.3)
          </h3>
          <p style={{ margin: '0 0 8px', fontSize: 13, color: 'var(--ink-muted)' }}>
            Predictor calls are shown exactly as reported by their source tools; MitoGEx does not
            issue independent clinical interpretations.
          </p>

          <PredictorGroupSection
            title="Pathogenicity Predictors"
            entries={variant.predictors?.pathogenicity}
          />
          <PredictorGroupSection
            title="Meta-Predictors"
            entries={variant.predictors?.meta_predictors}
          />
          <PredictorGroupSection
            title="Cancer-Specific Predictors"
            entries={variant.predictors?.cancer_specific}
          />
        </section>

        {/* PubMed References */}
        <section aria-label="PubMed references">
          <h3 style={{ margin: '0 0 8px', fontSize: 16, fontWeight: 700 }}>
            PubMed References
          </h3>
          {!variant.pubmed_ids || variant.pubmed_ids.length === 0 ? (
            <p style={{ margin: 0, fontSize: 14, color: 'var(--ink-muted)' }}>
              No curated PubMed references linked for this variant.
            </p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                {variant.pubmed_ids.map((pmid) => {
                  const st = pubmedState[pmid];
                  return (
                    <button
                      key={pmid}
                      type="button"
                      className="btn btn-sm"
                      disabled={st?.loading}
                      onClick={() => void handleLoadPubMed(pmid)}
                    >
                      <BookOpen size={14} aria-hidden="true" />
                      {st?.loading ? `Loading PMID:${pmid}…` : `Inspect PMID:${pmid}`}
                    </button>
                  );
                })}
              </div>

              {variant.pubmed_ids.map((pmid) => {
                const st = pubmedState[pmid];
                if (!st || st.loading) return null;
                if (st.error) {
                  return (
                    <div key={pmid} className="callout warning">
                      <span>
                        PMID {pmid}: {st.error}
                      </span>
                    </div>
                  );
                }
                if (!st.article) return null;
                const authors = Array.isArray(st.article.authors)
                  ? st.article.authors.join(', ')
                  : st.article.authors;
                return (
                  <div key={pmid} className="panel" style={{ padding: '12px 14px' }}>
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'flex-start',
                        gap: 10,
                      }}
                    >
                      <strong style={{ fontSize: 14 }}>{st.article.title}</strong>
                      <a
                        href={st.article.url || `https://pubmed.ncbi.nlm.nih.gov/${pmid}/`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="btn btn-sm"
                      >
                        PubMed
                        <ExternalLink size={13} aria-hidden="true" />
                      </a>
                    </div>
                    <div style={{ fontSize: 13, color: 'var(--ink-muted)', marginTop: 4 }}>
                      {authors || 'Authors unavailable'} · {st.article.journal} ({st.article.pubdate})
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </Dialog>
  );
};
