import { apiRequest } from './client';
import type { PublicShareInfo, ShareLink } from '../types/api';

export async function createShareLink(
  projectId: string,
  expiresInDays?: number | null,
): Promise<ShareLink> {
  return apiRequest<ShareLink>(`/api/projects/${encodeURIComponent(projectId)}/shares`, {
    method: 'POST',
    body: expiresInDays ? { expires_in_days: expiresInDays } : {},
  });
}

export async function listShareLinks(projectId: string): Promise<ShareLink[]> {
  const res = await apiRequest<ShareLink[] | { items: ShareLink[] }>(
    `/api/projects/${encodeURIComponent(projectId)}/shares`,
  );
  return Array.isArray(res) ? res : res.items ?? [];
}

export async function revokeShareLink(projectId: string, shareId: string): Promise<void> {
  await apiRequest(
    `/api/projects/${encodeURIComponent(projectId)}/shares/${encodeURIComponent(shareId)}`,
    { method: 'DELETE' },
  );
}

export async function fetchPublicShare(token: string): Promise<PublicShareInfo> {
  return apiRequest<PublicShareInfo>(`/api/share/${encodeURIComponent(token)}`, {
    skipAuthRefresh: true,
  });
}
