export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

const TOKEN_STORAGE_KEY = 'mitogex_access_token';
let accessToken: string | null =
  typeof window !== 'undefined' ? window.sessionStorage.getItem(TOKEN_STORAGE_KEY) : null;

let refreshPromise: Promise<string | null> | null = null;

export function getAccessToken(): string | null {
  return accessToken;
}

export function setAccessToken(token: string | null): void {
  accessToken = token;
  if (typeof window !== 'undefined') {
    if (token) {
      window.sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  }
}

async function tryRefreshToken(): Promise<string | null> {
  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch('/api/auth/refresh', {
          method: 'POST',
          credentials: 'include',
        });
        if (!res.ok) {
          setAccessToken(null);
          return null;
        }
        const data = (await res.json()) as { access_token?: string };
        const next = data.access_token ?? null;
        setAccessToken(next);
        return next;
      } catch {
        setAccessToken(null);
        return null;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

export interface RequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown;
  rawBody?: BodyInit;
  skipAuthRefresh?: boolean;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { body, rawBody, headers: extraHeaders, skipAuthRefresh = false, ...rest } = options;

  const makeHeaders = (token: string | null): Headers => {
    const h = new Headers(extraHeaders);
    if (body !== undefined && rawBody === undefined && !h.has('Content-Type')) {
      h.set('Content-Type', 'application/json');
    }
    if (token && !h.has('Authorization')) {
      h.set('Authorization', `Bearer ${token}`);
    }
    return h;
  };

  const payload: BodyInit | undefined =
    rawBody !== undefined ? rawBody : body !== undefined ? JSON.stringify(body) : undefined;

  let res = await fetch(path, {
    ...rest,
    credentials: 'include',
    headers: makeHeaders(accessToken),
    body: payload,
  });

  if (res.status === 401 && !skipAuthRefresh && !path.startsWith('/api/auth/')) {
    const refreshed = await tryRefreshToken();
    if (refreshed) {
      res = await fetch(path, {
        ...rest,
        credentials: 'include',
        headers: makeHeaders(refreshed),
        body: payload,
      });
    }
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errData = (await res.json()) as { detail?: unknown; message?: string };
      if (typeof errData.detail === 'string') {
        detail = errData.detail;
      } else if (Array.isArray(errData.detail) && errData.detail.length > 0) {
        const first = errData.detail[0] as { msg?: string; loc?: string[] };
        detail = first.msg ? `${(first.loc ?? []).join('.')}: ${first.msg}` : detail;
      } else if (typeof errData.message === 'string') {
        detail = errData.message;
      }
    } catch {
      const text = await res.text().catch(() => '');
      if (text) detail = text.slice(0, 240);
    }
    throw new ApiError(res.status, detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  const contentType = res.headers.get('content-type') ?? '';
  if (contentType.includes('application/json')) {
    return (await res.json()) as T;
  }
  return (await res.text()) as unknown as T;
}

export async function downloadAuthenticatedFile(url: string, fallbackFilename: string): Promise<void> {
  const headers = new Headers();
  if (accessToken) {
    headers.set('Authorization', `Bearer ${accessToken}`);
  }
  const res = await fetch(url, { credentials: 'include', headers });
  if (!res.ok) {
    throw new ApiError(res.status, `Download failed (${res.status})`);
  }
  const blob = await res.blob();
  const disposition = res.headers.get('content-disposition') ?? '';
  const match = /filename="?([^";]+)"?/i.exec(disposition);
  const filename = match?.[1] ?? fallbackFilename;

  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = objectUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
}
