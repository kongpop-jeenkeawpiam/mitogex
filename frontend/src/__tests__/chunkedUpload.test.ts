import { afterEach, describe, expect, it, vi } from 'vitest';
import { createChunkedUploader, isAllowedGenomicFilename } from '../utils/chunkedUpload';

describe('Chunked upload helper', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('validates allowed FASTQ and BAM extensions strictly', () => {
    expect(isAllowedGenomicFilename('TEST65015_1.fastq.gz')).toBe(true);
    expect(isAllowedGenomicFilename('sample_R2.fq.gz')).toBe(true);
    expect(isAllowedGenomicFilename('aligned.bam')).toBe(true);
    expect(isAllowedGenomicFilename('aligned.bam.bai')).toBe(true);
    expect(isAllowedGenomicFilename('notes.txt')).toBe(false);
    expect(isAllowedGenomicFilename('archive.zip')).toBe(false);
  });

  it('uploads file in chunks via init -> PUT chunk -> complete', async () => {
    const calls: string[] = [];
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input);
      calls.push(`${init?.method ?? 'GET'} ${url}`);

      if (url.endsWith('/uploads/init')) {
        return new Response(
          JSON.stringify({ upload_id: 'up-1', chunk_size: 4, uploaded_bytes: 0, status: 'pending' }),
          { status: 201, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.includes('/chunk?offset=')) {
        const offset = Number(new URL(`http://localhost${url}`).searchParams.get('offset'));
        const uploaded = Math.min(10, offset + 4);
        return new Response(
          JSON.stringify({
            upload_id: 'up-1',
            uploaded_bytes: uploaded,
            total_size: 10,
            progress: uploaded / 10,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/complete')) {
        return new Response(
          JSON.stringify({
            file: { id: 'f1', filename: 'S1_1.fastq.gz', size_bytes: 10 },
            pairing: { detected_input_type: 'fastq', samples: [], warnings: [] },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response('{}', { status: 200 });
    });

    const file = new File(['0123456789'], 'S1_1.fastq.gz', { type: 'application/gzip' });
    const statuses: string[] = [];
    let completed = false;

    const uploader = createChunkedUploader(
      'proj-1',
      file,
      'local-1',
      {
        onProgress: (st) => statuses.push(st.status),
        onCompleted: () => {
          completed = true;
        },
      },
      4,
    );

    await uploader.start();

    expect(completed).toBe(true);
    expect(statuses[statuses.length - 1]).toBe('completed');
    expect(calls).toEqual([
      'POST /api/projects/proj-1/uploads/init',
      'PUT /api/projects/proj-1/uploads/up-1/chunk?offset=0',
      'PUT /api/projects/proj-1/uploads/up-1/chunk?offset=4',
      'PUT /api/projects/proj-1/uploads/up-1/chunk?offset=8',
      'POST /api/projects/proj-1/uploads/up-1/complete',
    ]);
  });
});
