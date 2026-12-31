import { apiRequest } from './client';
import type {
  AdminComputeConfig,
  AdminComputeTestResult,
  AdminJobRow,
  AdminStats,
  AdminUserRow,
  CleanupResult,
  ComputeCapabilities,
  UserRole,
} from '../types/api';

export async function fetchComputeCapabilities(): Promise<ComputeCapabilities> {
  return apiRequest<ComputeCapabilities>('/api/compute/capabilities');
}

export async function fetchAdminStats(): Promise<AdminStats> {
  return apiRequest<AdminStats>('/api/admin/stats');
}

export async function fetchAdminCompute(): Promise<AdminComputeConfig> {
  return apiRequest<AdminComputeConfig>('/api/admin/compute');
}

export async function testAdminCompute(): Promise<AdminComputeTestResult> {
  return apiRequest<AdminComputeTestResult>('/api/admin/compute/test', { method: 'POST' });
}

export async function fetchAdminUsers(): Promise<AdminUserRow[]> {
  const res = await apiRequest<AdminUserRow[] | { items: AdminUserRow[] }>('/api/admin/users');
  return Array.isArray(res) ? res : res.items ?? [];
}

export async function updateAdminUser(
  userId: string,
  payload: {
    role?: UserRole;
    is_active?: boolean;
    quota_bytes?: number;
    max_concurrent_jobs?: number;
  },
): Promise<AdminUserRow> {
  return apiRequest<AdminUserRow>(`/api/admin/users/${encodeURIComponent(userId)}`, {
    method: 'PATCH',
    body: payload,
  });
}

export async function fetchAdminJobs(): Promise<AdminJobRow[]> {
  const res = await apiRequest<AdminJobRow[] | { items: AdminJobRow[] }>('/api/admin/jobs');
  return Array.isArray(res) ? res : res.items ?? [];
}

export async function triggerRetentionCleanup(): Promise<CleanupResult> {
  return apiRequest<CleanupResult>('/api/admin/cleanup', { method: 'POST' });
}
