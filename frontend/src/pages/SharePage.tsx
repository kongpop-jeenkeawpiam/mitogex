import React, { useEffect, useMemo, useState } from 'react';
import { useParams, useSearchParams } from 'react-router-dom';
import { fetchCohortSummary, type ResultsScope } from '../api/results';
import { fetchPublicShare } from '../api/shares';
import { AppShell } from '../components/layout/AppShell';
import { EmptyState } from '../components/common/EmptyState';
import { AlignmentQualityTab } from '../components/results/AlignmentQualityTab';
import { HaplogroupsTab } from '../components/results/HaplogroupsTab';
import { OverviewTab } from '../components/results/OverviewTab';
import { PhylogeneticTreeTab } from '../components/results/PhylogeneticTreeTab';
import { ReadQualityTab } from '../components/results/ReadQualityTab';
import { VariantsTab } from '../components/results/VariantsTab';
import type { CohortSummaryResponse, PublicShareInfo } from '../types/api';
import { formatDateTime } from '../utils/format';

type ShareTab =
  | 'overview'
  | 'variants'
  | 'read-quality'
  | 'alignment-quality'
  | 'haplogroups'
  | 'tree';

const VALID_SHARE_TABS: readonly ShareTab[] = [
  'overview',
  'variants',
  'read-quality',
  'alignment-quality',
  'haplogroups',
  'tree',
];

export const SharePage: React.FC = () => {
  const { token = '' } = useParams<{ token: string }>();
  const [searchParams, setSearchParams] = useSearchParams();

  const rawTab = searchParams.get('tab') as ShareTab | null;
  const activeTab: ShareTab = rawTab && VALID_SHARE_TABS.includes(rawTab) ? rawTab : 'variants';
  const querySample = searchParams.get('sample');

  const [shareInfo, setShareInfo] = useState<PublicShareInfo | null>(null);
  const [summary, setSummary] = useState<CohortSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const scope: ResultsScope = useMemo(() => ({ kind: 'share', token }), [token]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    Promise.all([fetchPublicShare(token), fetchCohortSummary(scope)])
      .then(([info, sum]) => {
        if (!active) return;
        setShareInfo(info);
        setSummary(sum);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof Error
            ? err.message
            : 'This share link is invalid, expired, or has been revoked.',
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [token, scope]);

  const samples = useMemo(() => {
    if (summary && summary.samples.length > 0) return summary.samples.map((s) => s.name);
    return shareInfo?.project?.samples ?? [];
  }, [summary, shareInfo]);

  const activeSample = useMemo(() => {
    if (querySample && samples.includes(querySample)) return querySample;
    return samples[0] ?? null;
  }, [querySample, samples]);

  const setTab = (tab: ShareTab, sampleOverride?: string) => {
    const next = new URLSearchParams(searchParams);
    next.set('tab', tab);
    if (sampleOverride) next.set('sample', sampleOverride);
    setSearchParams(next, { replace: true });
  };

  const handleSelectSample = (sample: string) => {
    const next = new URLSearchParams(searchParams);
    next.set('sample', sample);
    if (activeTab === 'overview') next.set('tab', 'variants');
    setSearchParams(next, { replace: true });
  };

  const projectName = shareInfo?.project?.name ?? summary?.project_name ?? 'Shared Report';

  const title =
    (activeTab === 'variants' || activeTab === 'read-quality' || activeTab === 'alignment-quality') &&
    activeSample
      ? activeSample
      : projectName;

  return (
    <AppShell
      readOnlyShare={{
        projectName,
        token,
      }}
      samples={samples}
      activeSample={activeSample ?? undefined}
      onSelectSample={handleSelectSample}
    >
      {loading ? (
        <p style={{ color: 'var(--ink-muted)' }}>Loading shared MitoGEx report…</p>
      ) : error || !shareInfo ? (
        <EmptyState
          title="Shared report unavailable"
          description={error || 'This share link could not be found.'}
        />
      ) : (
        <div>
          <div className="page-header">
            <div>
              <h2 className="page-title">{title}</h2>
              <p className="page-subtitle">
                Read-only shared report · {projectName} · Reference{' '}
                {summary?.reference || 'GRCh38 (rCRS)'}
                {shareInfo.expires_at ? ` · Expires ${formatDateTime(shareInfo.expires_at)}` : ''}
              </p>
            </div>
          </div>

          <div className="tabs-bar" role="tablist" aria-label="Shared report views">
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
          </div>

          {activeTab === 'overview' && (
            <OverviewTab
              scope={scope}
              summary={summary}
              loading={false}
              error={null}
              canShare={false}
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
        </div>
      )}
    </AppShell>
  );
};
