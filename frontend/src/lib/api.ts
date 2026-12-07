const API_BASE = '/api/v1';

class APIClient {
  private accessToken: string | null = sessionStorage.getItem('aurelia_access_token');
  private refreshToken: string | null = sessionStorage.getItem('aurelia_refresh_token');
  private refreshingPromise: Promise<boolean> | null = null;
  private onUnauthorized: (() => void) | null = null;

  private buildUrl(path: string): string {
    const clean = path.replace(/^\/api\/v1(?=\/|$)/, '');
    return `${API_BASE}${clean.startsWith('/') ? clean : `/${clean}`}`;
  }

  private async extractErrorMessage(res: Response, fallback: string): Promise<string> {
    try {
      const ct = res.headers.get('content-type') || '';
      if (ct.includes('application/json')) {
        const err = await res.json();
        if (typeof err?.detail === 'string') return err.detail;
        if (Array.isArray(err?.detail) && err.detail.length > 0) {
          return err.detail.map((d: any) => d?.msg || JSON.stringify(d)).join('; ');
        }
      }
    } catch {
      /* ignore parse failure */
    }
    return fallback;
  }

  setAuthFailureHandler(handler: () => void) {
    this.onUnauthorized = handler;
  }

  setTokens(access: string, refresh?: string) {
    this.accessToken = access;
    sessionStorage.setItem('aurelia_access_token', access);
    if (refresh) {
      this.refreshToken = refresh;
      sessionStorage.setItem('aurelia_refresh_token', refresh);
    }
  }

  clearTokens() {
    this.accessToken = null;
    this.refreshToken = null;
    sessionStorage.removeItem('aurelia_access_token');
    sessionStorage.removeItem('aurelia_refresh_token');
  }

  hasSession(): boolean {
    return Boolean(this.accessToken || this.refreshToken);
  }

  private async tryRefresh(): Promise<boolean> {
    if (this.refreshingPromise) return this.refreshingPromise;
    this.refreshingPromise = (async () => {
      try {
        const res = await fetch(this.buildUrl('/auth/refresh'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'include',
          body: JSON.stringify(this.refreshToken ? { refresh_token: this.refreshToken } : {}),
        });
        if (!res.ok) {
          this.clearTokens();
          return false;
        }
        const data = await res.json();
        this.setTokens(data.access_token, data.refresh_token);
        return true;
      } catch {
        this.clearTokens();
        return false;
      } finally {
        this.refreshingPromise = null;
      }
    })();
    return this.refreshingPromise;
  }

  async request<T = any>(path: string, options: RequestInit = {}, retry = true): Promise<T> {
    const cleanPath = path.replace(/^\/api\/v1(?=\/|$)/, '');
    const headers: Record<string, string> = {
      ...(options.headers as Record<string, string>),
    };
    if (!(options.body instanceof FormData) && !headers['Content-Type']) {
      headers['Content-Type'] = 'application/json';
    }
    if (this.accessToken) {
      headers['Authorization'] = `Bearer ${this.accessToken}`;
    }

    const res = await fetch(this.buildUrl(cleanPath), {
      ...options,
      headers,
      credentials: 'include',
    });

    if (
      res.status === 401 &&
      retry &&
      !cleanPath.startsWith('/auth/login') &&
      !cleanPath.startsWith('/auth/register')
    ) {
      const ok = await this.tryRefresh();
      if (ok) {
        return this.request<T>(cleanPath, options, false);
      }
      if (this.onUnauthorized) this.onUnauthorized();
    }

    if (!res.ok) {
      const msg = await this.extractErrorMessage(res, `Request failed (${res.status})`);
      throw new Error(msg);
    }

    if (res.status === 204) {
      return undefined as unknown as T;
    }

    const ct = res.headers.get('content-type') || '';
    if (ct.includes('application/json')) {
      return res.json();
    }
    if (ct.includes('text/html')) {
      throw new Error('API gateway returned an unexpected HTML page instead of JSON.');
    }
    return res as unknown as T;
  }

  async downloadBlob(path: string, filename: string, retry = true): Promise<void> {
    const cleanPath = path.replace(/^\/api\/v1(?=\/|$)/, '');
    const headers: Record<string, string> = {};
    if (this.accessToken) headers['Authorization'] = `Bearer ${this.accessToken}`;

    const res = await fetch(this.buildUrl(cleanPath), { headers, credentials: 'include' });
    if (res.status === 401 && retry) {
      const ok = await this.tryRefresh();
      if (ok) {
        return this.downloadBlob(cleanPath, filename, false);
      }
      if (this.onUnauthorized) this.onUnauthorized();
    }
    if (!res.ok) {
      const msg = await this.extractErrorMessage(res, 'Failed to download file');
      throw new Error(msg);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  async streamChat(
    message: string,
    sessionId: string | null,
    onMeta: (meta: { session_id: string; intent: string }) => void,
    onDelta: (delta: string) => void,
    onDone: () => void,
  ) {
    const doFetch = async () =>
      fetch(this.buildUrl('/ai/chat/stream'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(this.accessToken ? { Authorization: `Bearer ${this.accessToken}` } : {}),
        },
        credentials: 'include',
        body: JSON.stringify({ message, session_id: sessionId }),
      });

    let res = await doFetch();
    if (res.status === 401) {
      const refreshed = await this.tryRefresh();
      if (refreshed) {
        res = await doFetch();
      } else if (this.onUnauthorized) {
        this.onUnauthorized();
      }
    }
    if (!res.ok || !res.body) {
      const msg = await this.extractErrorMessage(res, 'Unable to connect to AI Assistant stream.');
      throw new Error(msg);
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';
      for (const line of lines) {
        if (!line.startsWith('data: ')) continue;
        try {
          const evt = JSON.parse(line.slice(6));
          if (evt.type === 'meta') onMeta(evt);
          else if (evt.type === 'delta') onDelta(evt.content);
          else if (evt.type === 'error') throw new Error(evt.content || 'Assistant error');
          else if (evt.type === 'done') onDone();
        } catch (err) {
          if (err instanceof Error && err.message !== 'Unexpected end of JSON input') {
            throw err;
          }
        }
      }
    }
  }
}

export const api = new APIClient();
