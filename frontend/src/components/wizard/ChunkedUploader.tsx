import React, { useRef, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  FileUp,
  Pause,
  Play,
  Trash2,
  X,
} from 'lucide-react';
import { deleteProjectFile, listProjectFiles } from '../../api/uploads';
import type { ProjectFilesResponse } from '../../types/api';
import {
  ALLOWED_GENOMIC_EXTENSIONS,
  createChunkedUploader,
  isAllowedGenomicFilename,
  type ChunkedUploadController,
  type UploadProgressState,
} from '../../utils/chunkedUpload';
import { formatBytes } from '../../utils/format';

interface ChunkedUploaderProps {
  projectId: string;
  filesInfo: ProjectFilesResponse | null;
  onFilesUpdated: (info: ProjectFilesResponse) => void;
}

export const ChunkedUploader: React.FC<ChunkedUploaderProps> = ({
  projectId,
  filesInfo,
  onFilesUpdated,
}) => {
  const [dragging, setDragging] = useState(false);
  const [uploads, setUploads] = useState<UploadProgressState[]>([]);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [removingId, setRemovingId] = useState<string | null>(null);
  const controllersRef = useRef<Map<string, ChunkedUploadController>>(new Map());
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const refreshFiles = async () => {
    const info = await listProjectFiles(projectId);
    onFilesUpdated(info);
  };

  const enqueueFiles = (fileList: FileList | File[]) => {
    const incoming = Array.from(fileList);
    if (incoming.length === 0) return;

    const rejected: string[] = [];
    const accepted: File[] = [];
    incoming.forEach((f) => {
      if (isAllowedGenomicFilename(f.name)) accepted.push(f);
      else rejected.push(f.name);
    });

    if (rejected.length > 0) {
      setValidationError(
        `Skipped unsupported file(s): ${rejected.join(', ')}. Allowed extensions: ${ALLOWED_GENOMIC_EXTENSIONS.join(', ')}.`,
      );
    } else {
      setValidationError(null);
    }

    accepted.forEach((file) => {
      const localId = `${file.name}-${file.size}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      const controller = createChunkedUploader(projectId, file, localId, {
        onProgress: (nextState) => {
          setUploads((prev) => {
            const exists = prev.some((u) => u.localId === localId);
            if (!exists) return [...prev, nextState];
            return prev.map((u) => (u.localId === localId ? nextState : u));
          });
        },
        onCompleted: () => {
          void refreshFiles();
        },
      });
      controllersRef.current.set(localId, controller);
      setUploads((prev) => [...prev, controller.getState()]);
      void controller.start();
    });
  };

  const handlePause = (localId: string) => {
    controllersRef.current.get(localId)?.pause();
  };

  const handleResume = (localId: string) => {
    void controllersRef.current.get(localId)?.resume();
  };

  const handleCancel = async (localId: string) => {
    const ctrl = controllersRef.current.get(localId);
    if (ctrl) {
      await ctrl.cancel();
      controllersRef.current.delete(localId);
    }
    setUploads((prev) => prev.filter((u) => u.localId !== localId));
  };

  const handleDeleteUploaded = async (fileId: string) => {
    setRemovingId(fileId);
    try {
      await deleteProjectFile(projectId, fileId);
      await refreshFiles();
    } catch (err) {
      setValidationError(err instanceof Error ? err.message : 'Unable to delete file.');
    } finally {
      setRemovingId(null);
    }
  };

  const activeUploads = uploads.filter((u) => u.status !== 'completed' && u.status !== 'cancelled');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {validationError && (
        <div className="callout warning" role="alert">
          <AlertTriangle size={18} aria-hidden="true" style={{ flexShrink: 0, marginTop: 1 }} />
          <span>{validationError}</span>
        </div>
      )}

      {/* Drag-and-Drop Zone */}
      <div
        className={`dropzone${dragging ? ' dragging' : ''}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          enqueueFiles(e.dataTransfer.files);
        }}
      >
        <FileUp size={28} color="var(--brand-blue)" aria-hidden="true" />
        <p style={{ margin: '10px 0 4px', fontWeight: 700, fontSize: 16 }}>
          Drop paired FASTQ or BAM files here
        </p>
        <p style={{ margin: '0 0 14px', fontSize: 13, color: 'var(--ink-muted)' }}>
          Supported formats: <code>.fastq.gz</code>, <code>.fastq</code>, <code>.fq.gz</code>,{' '}
          <code>.fq</code>, <code>.bam</code>, <code>.bai</code> · Resumable 2 MB chunked upload
        </p>
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".fastq.gz,.fq.gz,.fastq,.fq,.bam,.bai,.gz"
          style={{ display: 'none' }}
          onChange={(e) => {
            if (e.target.files) enqueueFiles(e.target.files);
            e.target.value = '';
          }}
        />
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => fileInputRef.current?.click()}
        >
          Choose sequencing files
        </button>
      </div>

      {/* Active chunked transfers */}
      {activeUploads.length > 0 && (
        <div className="panel">
          <h3 className="panel-title" style={{ marginBottom: 12 }}>
            Active Transfers ({activeUploads.length})
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {activeUploads.map((item) => {
              const pct =
                item.totalBytes > 0
                  ? Math.min(100, Math.round((item.uploadedBytes / item.totalBytes) * 100))
                  : 0;
              return (
                <div
                  key={item.localId}
                  style={{
                    border: '1px solid var(--border-hairline)',
                    borderRadius: 6,
                    padding: '10px 12px',
                  }}
                >
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 10,
                      flexWrap: 'wrap',
                    }}
                  >
                    <div>
                      <strong>{item.file.name}</strong>{' '}
                      <span className="tabular" style={{ fontSize: 12, color: 'var(--ink-muted)' }}>
                        ({formatBytes(item.uploadedBytes)} / {formatBytes(item.totalBytes)} · {pct}%)
                      </span>
                    </div>
                    <div style={{ display: 'flex', gap: 6 }}>
                      {item.status === 'uploading' && (
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() => handlePause(item.localId)}
                        >
                          <Pause size={13} aria-hidden="true" />
                          Pause
                        </button>
                      )}
                      {(item.status === 'paused' || item.status === 'error') && (
                        <button
                          type="button"
                          className="btn btn-sm btn-primary"
                          onClick={() => handleResume(item.localId)}
                        >
                          <Play size={13} aria-hidden="true" />
                          Resume
                        </button>
                      )}
                      <button
                        type="button"
                        className="btn btn-sm btn-danger"
                        onClick={() => void handleCancel(item.localId)}
                      >
                        <X size={13} aria-hidden="true" />
                        Cancel
                      </button>
                    </div>
                  </div>

                  <div
                    style={{
                      height: 7,
                      background: 'var(--surface-tint)',
                      borderRadius: 4,
                      overflow: 'hidden',
                      marginTop: 8,
                    }}
                    role="progressbar"
                    aria-valuenow={pct}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-label={`Upload progress for ${item.file.name}`}
                  >
                    <div
                      style={{
                        width: `${pct}%`,
                        height: '100%',
                        background:
                          item.status === 'error'
                            ? '#DC2626'
                            : item.status === 'paused'
                              ? '#E38B00'
                              : 'var(--brand-blue)',
                      }}
                    />
                  </div>

                  {item.error && (
                    <div style={{ marginTop: 6, fontSize: 12, color: 'var(--sev-pathogenic-ink)' }}>
                      {item.error}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Pairing Warnings */}
      {filesInfo && filesInfo.warnings.length > 0 && (
        <div className="callout warning" role="alert">
          <AlertTriangle size={18} aria-hidden="true" style={{ flexShrink: 0, marginTop: 1 }} />
          <div>
            <strong>Input validation warnings:</strong>
            <ul style={{ margin: '4px 0 0', paddingLeft: 18 }}>
              {filesInfo.warnings.map((w, i) => (
                <li key={i}>{w}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* Detected Samples & Pairing Table */}
      {filesInfo && filesInfo.samples.length > 0 && (
        <div>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginBottom: 8,
            }}
          >
            <h3 style={{ margin: 0, fontSize: 15, fontWeight: 700 }}>
              Detected Samples ({filesInfo.samples.length}) · Input type:{' '}
              <span style={{ textTransform: 'uppercase', color: 'var(--brand-blue)' }}>
                {filesInfo.detected_input_type}
              </span>
            </h3>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Sample</th>
                  <th>Type</th>
                  <th>Read 1 / BAM</th>
                  <th>Read 2 / Index (.bai)</th>
                  <th>Pairing status</th>
                </tr>
              </thead>
              <tbody>
                {filesInfo.samples.map((s) => (
                  <tr key={s.sample_name}>
                    <td>
                      <strong>{s.sample_name}</strong>
                    </td>
                    <td style={{ textTransform: 'uppercase' }}>{s.input_type}</td>
                    <td>{s.input_type === 'bam' ? s.bam_file || '—' : s.r1_file || 'Missing R1'}</td>
                    <td>
                      {s.input_type === 'bam'
                        ? s.bai_file || 'Auto-indexed'
                        : s.r2_file || 'Missing R2'}
                    </td>
                    <td>
                      {s.complete ? (
                        <span className="sev-badge" data-severity="benign">
                          <CheckCircle2 size={12} aria-hidden="true" />
                          <span>{s.status_note || 'Ready'}</span>
                        </span>
                      ) : (
                        <span className="sev-badge" data-severity="likely_pathogenic">
                          <span aria-hidden="true">◆</span>
                          <span>{s.status_note || 'Incomplete pair'}</span>
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Raw Uploaded Files Table */}
      {filesInfo && filesInfo.files.length > 0 && (
        <div>
          <h3 style={{ margin: '0 0 8px', fontSize: 15, fontWeight: 700 }}>
            Uploaded Files ({filesInfo.files.length})
          </h3>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Filename</th>
                  <th>Size</th>
                  <th>Sample</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {filesInfo.files.map((f) => (
                  <tr key={f.id}>
                    <td>{f.filename}</td>
                    <td>{formatBytes(f.size_bytes)}</td>
                    <td>{f.sample_name || '—'}</td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-sm btn-danger"
                        disabled={removingId === f.id}
                        onClick={() => void handleDeleteUploaded(f.id)}
                      >
                        <Trash2 size={13} aria-hidden="true" />
                        Remove
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
