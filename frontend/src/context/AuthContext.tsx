import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { fetchMe, loginUser, logoutUser, refreshSession, registerUser } from '../api/auth';
import { getAccessToken } from '../api/client';
import type { QuotaInfo, User } from '../types/api';

export type AuthModalMode = 'login' | 'register' | null;

interface AuthContextValue {
  user: User | null;
  quota: QuotaInfo | null;
  loading: boolean;
  authModalMode: AuthModalMode;
  openAuthModal: (mode: 'login' | 'register') => void;
  closeAuthModal: () => void;
  signIn: (email: string, password: string) => Promise<User>;
  signUp: (email: string, password: string, fullName: string) => Promise<User>;
  signOut: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [quota, setQuota] = useState<QuotaInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [authModalMode, setAuthModalMode] = useState<AuthModalMode>(null);

  const refreshProfile = useCallback(async () => {
    try {
      const me = await fetchMe();
      setUser(me.user);
      setQuota(me.quota);
    } catch {
      setUser(null);
      setQuota(null);
    }
  }, []);

  useEffect(() => {
    let active = true;
    const boot = async () => {
      try {
        if (!getAccessToken()) {
          await refreshSession().catch(() => null);
        }
        if (getAccessToken()) {
          const me = await fetchMe();
          if (active) {
            setUser(me.user);
            setQuota(me.quota);
          }
        }
      } catch {
        if (active) {
          setUser(null);
          setQuota(null);
        }
      } finally {
        if (active) setLoading(false);
      }
    };
    void boot();
    return () => {
      active = false;
    };
  }, []);

  const signIn = useCallback(async (email: string, password: string) => {
    const res = await loginUser({ email, password });
    setUser(res.user);
    try {
      const me = await fetchMe();
      setUser(me.user);
      setQuota(me.quota);
    } catch {
      // Keep logged-in user even if quota summary fails
    }
    setAuthModalMode(null);
    return res.user;
  }, []);

  const signUp = useCallback(async (email: string, password: string, fullName: string) => {
    const res = await registerUser({ email, password, full_name: fullName });
    setUser(res.user);
    try {
      const me = await fetchMe();
      setUser(me.user);
      setQuota(me.quota);
    } catch {
      // Keep registered user
    }
    setAuthModalMode(null);
    return res.user;
  }, []);

  const signOut = useCallback(async () => {
    await logoutUser();
    setUser(null);
    setQuota(null);
  }, []);

  const openAuthModal = useCallback((mode: 'login' | 'register') => {
    setAuthModalMode(mode);
  }, []);

  const closeAuthModal = useCallback(() => {
    setAuthModalMode(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        quota,
        loading,
        authModalMode,
        openAuthModal,
        closeAuthModal,
        signIn,
        signUp,
        signOut,
        refreshProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return ctx;
}
