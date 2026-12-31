import {
  cancelChunkedUpload,
  completeChunkedUpload,
  initChunkedUpload,
  putUploadChunk,
} from '../api/uploads';
import type { UploadCompleteResponse } from '../types/api';

export const DEFAULT_CHUNK_SIZE = 2 * 1024 * 1024; // 2 MB

export const ALLOWED_GENOMIC_EXTENSIONS = [
  '.fastq.gz',
  '.fq.gz',
  '.fastq',
  '.fq',
  '.bam',
  '.bai',
] as const;

export function isAllowedGenomicFilename(filename: string): boolean {
  const lower = filename.toLowerCase().trim();
  return ALLOWED_GENOMIC_EXTENSIONS.some((ext) => lower.endsWith(ext));
}

export async function computeFileSha256(file: File): Promise<string | undefined> {
  // Skip expensive in-browser hashing on files > 200 MB to avoid blocking UI;
  // server still verifies exact byte length on completion.
  if (file.size > 200 * 1024 * 1024) return undefined;
  if (typeof crypto === 'undefined' || !crypto.subtle) return undefined;
  try {
    const buffer = await file.arrayBuffer();
    const digest = await crypto.subtle.digest('SHA-256', buffer);
    return Array.from(new Uint8Array(digest))
      .map((b) => b.toString(16).padStart(2, '0'))
      .join('');
  } catch {
    return undefined;
  }
}

export type UploadItemStatus =
  | 'queued'
  | 'uploading'
  | 'paused'
  | 'completing'
  | 'completed'
  | 'error'
  | 'cancelled';

export interface UploadProgressState {
  localId: string;
  file: File;
  uploadId: string | null;
  chunkSize: number;
  uploadedBytes: number;
  totalBytes: number;
  status: UploadItemStatus;
  error: string | null;
  sha256?: string;
}

export interface ChunkedUploadCallbacks {
  onProgress: (state: UploadProgressState) => void;
  onCompleted: (response: UploadCompleteResponse) => void;
}

export interface ChunkedUploadController {
  start: () => Promise<void>;
  pause: () => void;
  resume: () => Promise<void>;
  cancel: () => Promise<void>;
  getState: () => UploadProgressState;
}

export function createChunkedUploader(
  projectId: string,
  file: File,
  localId: string,
  callbacks: ChunkedUploadCallbacks,
  chunkSize = DEFAULT_CHUNK_SIZE,
): ChunkedUploadController {
  let state: UploadProgressState = {
    localId,
    file,
    uploadId: null,
    chunkSize,
    uploadedBytes: 0,
    totalBytes: file.size,
    status: 'queued',
    error: null,
  };

  let abortController: AbortController | null = null;
  let paused = false;
  let cancelled = false;

  const emit = (patch: Partial<UploadProgressState>) => {
    state = { ...state, ...patch };
    callbacks.onProgress(state);
  };

  const pumpChunks = async (): Promise<void> => {
    if (cancelled || paused) return;

    try {
      if (!state.uploadId) {
        emit({ status: 'uploading', error: null });
        const sha256 = await computeFileSha256(file);
        if (cancelled || paused) return;
        const init = await initChunkedUpload(projectId, {
          filename: file.name,
          total_size: file.size,
          chunk_size: state.chunkSize,
          sha256,
        });
        emit({
          uploadId: init.upload_id,
          chunkSize: init.chunk_size || state.chunkSize,
          uploadedBytes: init.uploaded_bytes || 0,
          sha256,
        });
      } else {
        emit({ status: 'uploading', error: null });
      }

      const activeUploadId = state.uploadId!;
      while (state.uploadedBytes < file.size) {
        if (cancelled || paused) return;
        const start = state.uploadedBytes;
        const end = Math.min(start + state.chunkSize, file.size);
        const slice = file.slice(start, end);
        abortController = new AbortController();
        const res = await putUploadChunk(
          projectId,
          activeUploadId,
          start,
          slice,
          abortController.signal,
        );
        emit({ uploadedBytes: res.uploaded_bytes });
      }

      if (cancelled || paused) return;
      emit({ status: 'completing' });
      const completeRes = await completeChunkedUpload(projectId, activeUploadId, state.sha256);
      emit({ status: 'completed', uploadedBytes: file.size });
      callbacks.onCompleted(completeRes);
    } catch (err) {
      if (cancelled) {
        emit({ status: 'cancelled' });
        return;
      }
      if (paused || (err instanceof DOMException && err.name === 'AbortError')) {
        emit({ status: 'paused' });
        return;
      }
      const message = err instanceof Error ? err.message : 'Upload failed';
      emit({ status: 'error', error: message });
    } finally {
      abortController = null;
    }
  };

  return {
    start: async () => {
      paused = false;
      cancelled = false;
      await pumpChunks();
    },
    pause: () => {
      paused = true;
      abortController?.abort();
      if (state.status === 'uploading' || state.status === 'queued') {
        emit({ status: 'paused' });
      }
    },
    resume: async () => {
      if (cancelled || state.status === 'completed') return;
      paused = false;
      await pumpChunks();
    },
    cancel: async () => {
      cancelled = true;
      paused = false;
      abortController?.abort();
      if (state.uploadId) {
        await cancelChunkedUpload(projectId, state.uploadId).catch(() => undefined);
      }
      emit({ status: 'cancelled' });
    },
    getState: () => state,
  };
}
