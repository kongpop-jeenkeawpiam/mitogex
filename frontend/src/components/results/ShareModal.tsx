import React, { useEffect, useState } from 'react';
import { AlertCircle, Check, Copy, Link2, Trash2 } from 'lucide-react';
import { createShareLink, listShareLinks, revokeShareLink } from '../../api/shares';
import type { ShareLink } from '../../types/api';
import { formatDateTime } from '../../utils/format';
import { Dialog } from '../common/Dialog';

interface ShareModalProps {
  open: boolean;
  onClose: () => void;
  projectId: string;
  projectName: string;
}

export const ShareModal: React.FC<ShareModalProps> = ({
  open,
  onClose,
  projectId,
  projectName,
}) => {
  const [links, setLinks] = useState<ShareLink[]>([]);
  const [loading, setLoading] = useState(false);
  const [creating, setCreating] = useState(false);
  const [expiryDays, setExpiryDays] = useState<string>('14');
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadLinks = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listShareLinks(projectId);
      setLinks(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load share links.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (open) {
      void loadLinks();
    }
  }, [open, projectId]);

  const resolvePublicUrl = (link: ShareLink): string => {
    if (link.url && link.url.startsWith('http')) return link.url;
    return `${window.location.origin}/share/${link.token}`;
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    setError(null);
    try {
      const parsedDays = expiryDays === 'never' ? null : Number.parseInt(expiryDays, 10);
      const created = await createShareLink(projectId, parsedDays);
      setLinks((prev) => [created, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create share link.');
    } finally {
      setCreating(false);
    }
  };

  const handleRevoke = async (shareId: string) => {
    setError(null);
    try {
      await revokeShareLink(projectId, shareId);
      setLinks((prev) =>
        prev.map((item) =>
          item.id === shareId ? { ...item, revoked_at: new Date().toISOString() } : item,
        ),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to revoke share link.');
    }
  };

  const handleCopy = async (link: ShareLink) => {
    try {
      await navigator.clipboard.writeText(resolvePublicUrl(link));
      setCopiedId(link.id);
      window.setTimeout(() => setCopiedId(null), 2000);
    } catch {
      setError('Clipboard access was denied. Please copy the link manually.');
    }
  };

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Share read-only report online"
      subtitle={`Create a public link for "${projectName}". Recipients can inspect all interactive results and export tables without signing in.`}
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        {error && (
          <div className="callout error" role="alert">
            <AlertCircle size={18} aria-hidden="true" style={{ flexShrink: 0 }} />
            <span>{error}</span>
          </div>
        )}

        <form
          onSubmit={handleCreate}
          style={{
            display: 'flex',
            gap: 10,
            alignItems: 'flex-end',
            flexWrap: 'wrap',
            padding: 14,
            border: '1px solid var(--border-hairline)',
            borderRadius: 6,
            background: 'var(--surface-muted)',
          }}
        >
          <div style={{ flex: 1, minWidth: 180 }}>
            <label htmlFor="share-expiry-select" className="field-label">
              Link expiration
            </label>
            <select
              id="share-expiry-select"
              className="select"
              style={{ width: '100%' }}
              value={expiryDays}
              onChange={(e) => setExpiryDays(e.target.value)}
            >
              <option value="7">Expires in 7 days</option>
              <option value="14">Expires in 14 days</option>
              <option value="30">Expires in 30 days</option>
              <option value="90">Expires in 90 days</option>
              <option value="never">No expiration</option>
            </select>
          </div>
          <button type="submit" className="btn btn-primary" disabled={creating}>
            <Link2 size={15} aria-hidden="true" />
            {creating ? 'Creating link…' : 'Create share link'}
          </button>
        </form>

        <div>
          <h3 style={{ margin: '0 0 10px', fontSize: 15, fontWeight: 700 }}>
            Existing share links
          </h3>
          {loading ? (
            <p style={{ color: 'var(--ink-muted)', margin: 0 }}>Loading share links…</p>
          ) : links.length === 0 ? (
            <p style={{ color: 'var(--ink-muted)', margin: 0 }}>
              No share links have been created for this project yet.
            </p>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Share URL</th>
                    <th>Expires</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {links.map((link) => {
                    const url = resolvePublicUrl(link);
                    const isRevoked = Boolean(link.revoked_at);
                    return (
                      <tr key={link.id}>
                        <td style={{ maxWidth: 280 }}>
                          <code
                            style={{
                              fontFamily: 'var(--font-mono)',
                              fontSize: 12,
                              wordBreak: 'break-all',
                            }}
                          >
                            {url}
                          </code>
                        </td>
                        <td>{link.expires_at ? formatDateTime(link.expires_at) : 'Never'}</td>
                        <td>
                          {isRevoked ? (
                            <span className="sev-badge" data-severity="na">
                              — Revoked
                            </span>
                          ) : (
                            <span className="sev-badge" data-severity="benign">
                              ✓ Active
                            </span>
                          )}
                        </td>
                        <td>
                          <div style={{ display: 'flex', gap: 6 }}>
                            {!isRevoked && (
                              <>
                                <button
                                  type="button"
                                  className="btn btn-sm"
                                  onClick={() => void handleCopy(link)}
                                >
                                  {copiedId === link.id ? (
                                    <>
                                      <Check size={14} aria-hidden="true" />
                                      Copied
                                    </>
                                  ) : (
                                    <>
                                      <Copy size={14} aria-hidden="true" />
                                      Copy
                                    </>
                                  )}
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-sm btn-danger"
                                  onClick={() => void handleRevoke(link.id)}
                                >
                                  <Trash2 size={14} aria-hidden="true" />
                                  Revoke
                                </button>
                              </>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </Dialog>
  );
};
