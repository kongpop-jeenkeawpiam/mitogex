import { apiRequest } from './client';
import type {
  InputType,
  LogsResponse,
  PipelineParameters,
  PipelineRunDetail,
  PipelineStep,
  ProjectDetail,
  ProjectListResponse,
} from '../types/api';

export async function listProjects(): Promise<ProjectListResponse> {
  return apiRequest<ProjectListResponse>('/api/projects');
}

export async function fetchDemoProject(): Promise<ProjectDetail> {
  return apiRequest<ProjectDetail>('/api/projects/demo', { skipAuthRefresh: true });
}

export async function fetchProject(projectId: string): Promise<ProjectDetail> {
  return apiRequest<ProjectDetail>(`/api/projects/${encodeURIComponent(projectId)}`);
}

export async function createProject(payload: {
  name: string;
  description?: string;
  input_type?: InputType;
}): Promise<ProjectDetail> {
  return apiRequest<ProjectDetail>('/api/projects', {
    method: 'POST',
    body: payload,
  });
}

export async function deleteProject(projectId: string): Promise<void> {
  await apiRequest(`/api/projects/${encodeURIComponent(projectId)}`, {
    method: 'DELETE',
  });
}

export async function launchProjectRun(
  projectId: string,
  parameters: PipelineParameters,
): Promise<PipelineRunDetail> {
  return apiRequest<PipelineRunDetail>(`/api/projects/${encodeURIComponent(projectId)}/run`, {
    method: 'POST',
    body: { parameters },
  });
}

export async function cancelProjectRun(projectId: string): Promise<PipelineRunDetail> {
  return apiRequest<PipelineRunDetail>(`/api/projects/${encodeURIComponent(projectId)}/cancel`, {
    method: 'POST',
  });
}

export async function fetchProjectSteps(projectId: string): Promise<{
  run?: PipelineRunDetail | null;
  steps: PipelineStep[];
  status?: string;
}> {
  const res = await apiRequest<
    | PipelineRunDetail
    | {
        run?: PipelineRunDetail | null;
        steps?: PipelineStep[];
        status?: string;
        project_status?: string;
      }
  >(`/api/projects/${encodeURIComponent(projectId)}/steps`);

  const resolvedStatus =
    'project_status' in res && res.project_status
      ? res.project_status
      : 'status' in res
        ? res.status
        : undefined;

  if ('steps' in res && Array.isArray(res.steps)) {
    return {
      run: 'run' in res ? res.run : (res as PipelineRunDetail),
      steps: res.steps,
      status: resolvedStatus,
    };
  }
  const run = 'run' in res ? res.run : null;
  return {
    run,
    steps: run?.steps ?? [],
    status: resolvedStatus ?? run?.status,
  };
}

export async function fetchProjectLogs(
  projectId: string,
  offset = 0,
  limit = 500,
): Promise<LogsResponse> {
  const params = new URLSearchParams({ offset: String(offset), limit: String(limit) });
  return apiRequest<LogsResponse>(
    `/api/projects/${encodeURIComponent(projectId)}/logs?${params.toString()}`,
  );
}
