import { apiRequest, downloadAuthenticatedFile, getAccessToken } from './client';
import type {
  CohortSummaryResponse,
  HaplogroupsResponse,
  ReportsResponse,
  TreeResponse,
  VariantsResponse,
} from '../types/api';

export type ResultsScope =
  | { kind: 'project'; projectId: string }
  | { kind: 'share'; token: string };

export function resultsBasePath(scope: ResultsScope): string {
  if (scope.kind === 'share') {
    return `/api/share/${encodeURIComponent(scope.token)}/results`;
  }
  return `/api/projects/${encodeURIComponent(scope.projectId)}/results`;
}

export async function fetchCohortSummary(scope: ResultsScope): Promise<CohortSummaryResponse> {
  return apiRequest<CohortSummaryResponse>(`${resultsBasePath(scope)}/summary`);
}

export interface VariantQueryParams {
  search?: string;
  gene?: string;
  filter_pass?: boolean;
  disease_only?: boolean;
  min_heteroplasmy?: number;
  max_heteroplasmy?: number;
  sort_by?: string;
  sort_dir?: 'asc' | 'desc';
}

export async function fetchSampleVariants(
  scope: ResultsScope,
  sample: string,
  params: VariantQueryParams = {},
): Promise<VariantsResponse> {
  const qs = new URLSearchParams();
  if (params.search) qs.set('search', params.search);
  if (params.gene) qs.set('gene', params.gene);
  if (params.filter_pass) qs.set('filter_pass', 'true');
  if (params.disease_only) qs.set('disease_only', 'true');
  if (params.min_heteroplasmy !== undefined) qs.set('min_heteroplasmy', String(params.min_heteroplasmy));
  if (params.max_heteroplasmy !== undefined) qs.set('max_heteroplasmy', String(params.max_heteroplasmy));
  if (params.sort_by) qs.set('sort_by', params.sort_by);
  if (params.sort_dir) qs.set('sort_dir', params.sort_dir);

  const queryStr = qs.toString();
  const suffix = queryStr ? `?${queryStr}` : '';
  return apiRequest<VariantsResponse>(
    `${resultsBasePath(scope)}/samples/${encodeURIComponent(sample)}/variants${suffix}`,
  );
}

export async function fetchHaplogroups(scope: ResultsScope): Promise<HaplogroupsResponse> {
  return apiRequest<HaplogroupsResponse>(`${resultsBasePath(scope)}/haplogroups`);
}

export async function fetchPhylogeneticTree(scope: ResultsScope): Promise<TreeResponse> {
  return apiRequest<TreeResponse>(`${resultsBasePath(scope)}/tree`);
}

export async function fetchReportsManifest(
  scope: ResultsScope,
  sample?: string,
): Promise<ReportsResponse> {
  const qs = sample ? `?sample=${encodeURIComponent(sample)}` : '';
  return apiRequest<ReportsResponse>(`${resultsBasePath(scope)}/reports${qs}`);
}

export function buildReportFileUrl(scope: ResultsScope, entryUrlOrPath: string): string {
  const base =
    entryUrlOrPath.startsWith('/api/') ||
    entryUrlOrPath.startsWith('http://') ||
    entryUrlOrPath.startsWith('https://')
      ? entryUrlOrPath
      : `${resultsBasePath(scope)}/reports/file/${entryUrlOrPath.replace(/^\/+/, '')}`;

  if (scope.kind === 'project') {
    const token = getAccessToken();
    if (token && !base.includes('token=')) {
      const sep = base.includes('?') ? '&' : '?';
      return `${base}${sep}token=${encodeURIComponent(token)}`;
    }
  }
  return base;
}

export async function exportVariantsCsv(scope: ResultsScope, sample?: string): Promise<void> {
  const qs = sample ? `?sample=${encodeURIComponent(sample)}` : '';
  const url = `${resultsBasePath(scope)}/export/variants.csv${qs}`;
  await downloadAuthenticatedFile(url, sample ? `${sample}_variants.csv` : 'mitogex_variants.csv');
}

export async function exportVariantsXlsx(scope: ResultsScope, sample?: string): Promise<void> {
  const qs = sample ? `?sample=${encodeURIComponent(sample)}` : '';
  const url = `${resultsBasePath(scope)}/export/variants.xlsx${qs}`;
  await downloadAuthenticatedFile(url, sample ? `${sample}_variants.xlsx` : 'mitogex_variants.xlsx');
}

export async function exportOfflineBundle(scope: ResultsScope): Promise<void> {
  const url = `${resultsBasePath(scope)}/export/bundle.zip`;
  await downloadAuthenticatedFile(url, 'mitogex_results_bundle.zip');
}
