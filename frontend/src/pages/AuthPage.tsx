import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertCircle } from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { useAuth } from '../context/AuthContext';

interface AuthPageProps {
  mode: 'login' | 'register';
}

export const AuthPage: React.FC<AuthPageProps> = ({ mode }) => {
  const { signIn, signUp } = useAuth();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const isRegister = mode === 'register';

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
      navigate('/');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell>
      <div style={{ maxWidth: 440, margin: '24px auto' }} className="panel">
        <h2 className="page-title" style={{ fontSize: 26, marginBottom: 6 }}>
          {isRegister ? 'Create a MitoGEx account' : 'Sign in to MitoGEx'}
        </h2>
        <p className="page-subtitle" style={{ marginBottom: 18 }}>
          {isRegister
            ? 'Run private mitochondrial DNA pipelines on GRCh38 (rCRS) and share interactive reports.'
            : 'Access your projects, uploads, and live pipeline monitor.'}
        </p>

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          {error && (
            <div className="callout error" role="alert">
              <AlertCircle size={18} aria-hidden="true" style={{ flexShrink: 0 }} />
              <span>{error}</span>
            </div>
          )}

          {isRegister && (
            <div>
              <label htmlFor="page-auth-name" className="field-label">
                Full name
              </label>
              <input
                id="page-auth-name"
                type="text"
                className="input"
                style={{ width: '100%' }}
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
              />
            </div>
          )}

          <div>
            <label htmlFor="page-auth-email" className="field-label">
              Email address
            </label>
            <input
              id="page-auth-email"
              type="email"
              className="input"
              style={{ width: '100%' }}
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          <div>
            <label htmlFor="page-auth-password" className="field-label">
              Password
            </label>
            <input
              id="page-auth-password"
              type="password"
              className="input"
              style={{ width: '100%' }}
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>

          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting
              ? isRegister
                ? 'Creating account…'
                : 'Signing in…'
              : isRegister
                ? 'Create account'
                : 'Sign in'}
          </button>

          <div style={{ fontSize: 13, color: 'var(--ink-muted)', textAlign: 'center' }}>
            {isRegister ? (
              <>
                Already have an account? <Link to="/login">Sign in</Link>
              </>
            ) : (
              <>
                Need an account? <Link to="/register">Register</Link>
              </>
            )}
          </div>
        </form>
      </div>
    </AppShell>
  );
};
