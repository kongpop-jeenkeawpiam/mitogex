import React, { useState } from 'react';
import { AlertCircle } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { Dialog } from './Dialog';

export const AuthModal: React.FC = () => {
  const { authModalMode, closeAuthModal, openAuthModal, signIn, signUp } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!authModalMode) return null;

  const isRegister = authModalMode === 'register';

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (isRegister) {
        await signUp(email.trim(), password, fullName.trim());
      } else {
        await signIn(email.trim(), password);
      }
      setPassword('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog
      open={Boolean(authModalMode)}
      onClose={closeAuthModal}
      size="narrow"
      title={isRegister ? 'Create a MitoGEx account' : 'Sign in to MitoGEx'}
      subtitle={
        isRegister
          ? 'Upload FASTQ or BAM files, configure pipeline runs, and share reports online.'
          : 'Access your private mitochondrial genome projects and run monitor.'
      }
    >
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        {error && (
          <div className="callout error" role="alert">
            <AlertCircle size={18} aria-hidden="true" style={{ flexShrink: 0, marginTop: 1 }} />
            <span>{error}</span>
          </div>
        )}

        {isRegister && (
          <div>
            <label htmlFor="auth-modal-name" className="field-label">
              Full name
            </label>
            <input
              id="auth-modal-name"
              type="text"
              className="input"
              style={{ width: '100%' }}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              autoComplete="name"
              required
              minLength={2}
              placeholder="Dr. Jane Doe"
            />
          </div>
        )}

        <div>
          <label htmlFor="auth-modal-email" className="field-label">
            Email address
          </label>
          <input
            id="auth-modal-email"
            type="email"
            className="input"
            style={{ width: '100%' }}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="email"
            required
            placeholder="researcher@institution.edu"
          />
        </div>

        <div>
          <label htmlFor="auth-modal-password" className="field-label">
            Password
          </label>
          <input
            id="auth-modal-password"
            type="password"
            className="input"
            style={{ width: '100%' }}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete={isRegister ? 'new-password' : 'current-password'}
            required
            minLength={8}
            placeholder="At least 8 characters"
          />
        </div>

        <button type="submit" className="btn btn-primary" disabled={submitting} style={{ width: '100%' }}>
          {submitting
            ? isRegister
              ? 'Creating account…'
              : 'Signing in…'
            : isRegister
              ? 'Create account'
              : 'Sign in'}
        </button>

        <div style={{ textAlign: 'center', fontSize: 13, color: 'var(--ink-muted)' }}>
          {isRegister ? (
            <>
              Already have an account?{' '}
              <button
                type="button"
                onClick={() => {
                  setError(null);
                  openAuthModal('login');
                }}
                style={{ background: 'none', border: 'none', color: 'var(--brand-blue)', fontWeight: 700, padding: 0 }}
              >
                Sign in
              </button>
            </>
          ) : (
            <>
              New to MitoGEx?{' '}
              <button
                type="button"
                onClick={() => {
                  setError(null);
                  openAuthModal('register');
                }}
                style={{ background: 'none', border: 'none', color: 'var(--brand-blue)', fontWeight: 700, padding: 0 }}
              >
                Register an account
              </button>
            </>
          )}
        </div>
      </form>
    </Dialog>
  );
};
