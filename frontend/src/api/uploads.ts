import { apiRequest } from './client';
import type {
  ProjectFilesResponse,
  UploadChunkResponse,
  UploadCompleteResponse,
  UploadInitResponse,
} from '../types/api';

export async function initChunkedUpload(
  projectId: string,
  payload: { filename: string; total_size: number; chunk_size?: number; sha256?: string },
): Promise<UploadInitResponse> {
  return apiRequest<UploadInitResponse>(
    `/api/projects/${encodeURIComponent(projectId)}/uploads/init`,
    {
      method: 'POST',
      body: payload,
    },
  );
}

export async function putUploadChunk(
  projectId: string,
  uploadId: string,
  offset: number,
  chunk: Blob,
  signal?: AbortSignal,
): Promise<UploadChunkResponse> {
  return apiRequest<UploadChunkResponse>(
    `/api/projects/${encodeURIComponent(projectId)}/uploads/${encodeURIComponent(uploadId)}/chunk?offset=${offset}`,
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/octet-stream' },
      rawBody: chunk,
      signal,
    },
  );
}

export async function completeChunkedUpload(
  projectId: string,
  uploadId: string,
  sha256?: string,
): Promise<UploadCompleteResponse> {
  return apiRequest<UploadCompleteResponse>(
    `/api/projects/${encodeURIComponent(projectId)}/uploads/${encodeURIComponent(uploadId)}/complete`,
    {
      method: 'POST',
      body: sha256 ? { sha256 } : {},
    },
  );
}

export async function cancelChunkedUpload(projectId: string, uploadId: string): Promise<void> {
  await apiRequest(
    `/api/projects/${encodeURIComponent(projectId)}/uploads/${encodeURIComponent(uploadId)}`,
    { method: 'DELETE' },
  );
}

export async function listProjectFiles(projectId: string): Promise<ProjectFilesResponse> {
  return apiRequest<ProjectFilesResponse>(
    `/api/projects/${encodeURIComponent(projectId)}/files`,
  );
}

export async function deleteProjectFile(projectId: string, fileId: string): Promise<void> {
  await apiRequest(
    `/api/projects/${encodeURIComponent(projectId)}/files/${encodeURIComponent(fileId)}`,
    { method: 'DELETE' },
  );
}
