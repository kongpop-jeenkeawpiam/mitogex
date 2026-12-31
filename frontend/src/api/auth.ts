import { apiRequest, setAccessToken } from './client';
import type { AuthResponse, MeResponse } from '../types/api';

export async function registerUser(payload: {
  email: string;
  password: string;
  full_name: string;
}): Promise<AuthResponse> {
  const res = await apiRequest<AuthResponse>('/api/auth/register', {
    method: 'POST',
    body: payload,
    skipAuthRefresh: true,
  });
  setAccessToken(res.access_token);
  return res;
}

export async function loginUser(payload: {
  email: string;
  password: string;
}): Promise<AuthResponse> {
  const res = await apiRequest<AuthResponse>('/api/auth/login', {
    method: 'POST',
    body: payload,
    skipAuthRefresh: true,
  });
  setAccessToken(res.access_token);
  return res;
}

export async function refreshSession(): Promise<AuthResponse> {
  const res = await apiRequest<AuthResponse>('/api/auth/refresh', {
    method: 'POST',
    skipAuthRefresh: true,
  });
  setAccessToken(res.access_token);
  return res;
}

export async function logoutUser(): Promise<void> {
  try {
    await apiRequest('/api/auth/logout', { method: 'POST', skipAuthRefresh: true });
  } finally {
    setAccessToken(null);
  }
}

export async function fetchMe(): Promise<MeResponse> {
  return apiRequest<MeResponse>('/api/auth/me');
}
