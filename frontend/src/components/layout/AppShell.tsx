import React, { useEffect, useState } from 'react';
import { Menu, Sparkles } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { LeftRail, type LeftRailProps } from './LeftRail';

interface AppShellProps extends Omit<LeftRailProps, 'openMobile' | 'onCloseMobile'> {
  showGuestDemoBanner?: boolean;
  children: React.ReactNode;
}

export const AppShell: React.FC<AppShellProps> = ({
  showGuestDemoBanner = false,
  children,
  ...railProps
}) => {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const { user, openAuthModal } = useAuth();

  useEffect(() => {
    if (!mobileMenuOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setMobileMenuOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [mobileMenuOpen]);

  return (
    <div className="app-shell">
      <header className="mobile-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <img
            src="/images/mitogex-logo.png"
            alt="MitoGEx logo"
            className="rail-logo"
            width={26}
            height={26}
          />
          <strong style={{ fontSize: 19, letterSpacing: '-0.02em' }}>MitoGEx</strong>
        </div>
        <button
          type="button"
          className="mobile-menu-btn"
          onClick={() => setMobileMenuOpen(true)}
          aria-expanded={mobileMenuOpen}
          aria-label="Open navigation menu"
        >
          <Menu size={18} aria-hidden="true" />
          Menu
        </button>
      </header>

      <LeftRail
        {...railProps}
        openMobile={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      <div className="work-area">
        {showGuestDemoBanner && !user && !railProps.readOnlyShare && (
          <div className="guest-banner" role="region" aria-label="Guest demo notice">
            <div className="guest-banner-text">
              <Sparkles size={16} color="var(--brand-blue)" aria-hidden="true" />
              <span>
                <strong>Viewing public Demo Cohort</strong> — Sign in to upload and analyze your own
                FASTQ/BAM files.
              </span>
            </div>
            <div style={{ display: 'flex', gap: 8 }}>
              <button
                type="button"
                className="btn btn-sm btn-primary"
                onClick={() => openAuthModal('login')}
              >
                Sign in
              </button>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => openAuthModal('register')}
              >
                Register
              </button>
            </div>
          </div>
        )}

        <main className="main-content">{children}</main>
      </div>
    </div>
  );
};
