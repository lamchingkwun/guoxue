const CLIENT_ID_KEY = 'suanmin_client_id_v1';
const API_BASE_KEY = 'suanmin_api_base_v1';

export function getClientId() {
  try {
    let cid = localStorage.getItem(CLIENT_ID_KEY);
    if (!cid || !/^[A-Za-z0-9_-]{4,64}$/.test(cid)) {
      cid = `cli-${Math.random().toString(36).slice(2, 10)}${Date.now().toString(36).slice(-4)}`;
      localStorage.setItem(CLIENT_ID_KEY, cid);
    }
    return cid;
  } catch {
    return 'default';
  }
}

export function getApiBase() {
  try {
    const runtimeOverride = (localStorage.getItem(API_BASE_KEY) || '').trim();
    if (runtimeOverride) return runtimeOverride.replace(/\/+$/, '');
  } catch {
    /* ignore */
  }
  const buildBase = String(import.meta.env.VITE_API_BASE || '').trim();
  return buildBase.replace(/\/+$/, '');
}

export function setApiBase(url) {
  try {
    const clean = String(url || '').trim().replace(/\/+$/, '');
    if (clean) localStorage.setItem(API_BASE_KEY, clean);
    else localStorage.removeItem(API_BASE_KEY);
  } catch {
    /* ignore */
  }
}

export function isStaticPagesWithoutBackend() {
  if (typeof window === 'undefined') return false;
  return window.location.hostname.endsWith('github.io') && !getApiBase();
}

export function installApiFetchInterceptor() {
  if (typeof window === 'undefined' || window.__suanminFetchInstalled) return;
  const origFetch = window.fetch.bind(window);
  window.__suanminFetchInstalled = true;

  window.fetch = (input, init = {}) => {
    let target = input;
    const isRelativeApi = typeof input === 'string' && input.startsWith('/api/');
    if (isRelativeApi) {
      const base = getApiBase();
      if (base) target = `${base}${input}`;
      const headers = new Headers(init.headers || {});
      if (!headers.has('X-Client-Id')) {
        headers.set('X-Client-Id', getClientId());
      }
      return origFetch(target, { ...init, headers });
    }
    return origFetch(input, init);
  };
}
