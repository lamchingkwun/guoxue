import { readSetting, randomId } from './preferences.js';
let volatileId;
const CLIENT_ID_KEY = 'suanmin_client_id_v1';
const API_BASE_KEY = 'suanmin_api_base_v1';

export function getClientId() {
  try {
    let cid = localStorage.getItem(CLIENT_ID_KEY);
    if (!cid || !/^[A-Za-z0-9_-]{4,64}$/.test(cid)) {
      cid = 'cli-' + randomId();
      localStorage.setItem(CLIENT_ID_KEY, cid);
    }
    return cid;
  } catch {
    return volatileId ||= 'cli-' + randomId();
  }
}

export function getApiBase() {
  try {
    const runtimeOverride = (localStorage.getItem(API_BASE_KEY) || '').trim();
    if (runtimeOverride) return runtimeOverride.replace(/\/+$/, '');
  } catch {
    /* ignore */
  }
  const buildBase = String(import.meta.env?.VITE_API_BASE || '').trim();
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

export function validEndpoint(url) {
  try {
    const u = new URL(url);
    return !u.username && !u.password && !u.search && !u.hash &&
      (u.protocol === 'https:' || (u.protocol === 'http:' && ['localhost', '127.0.0.1', '[::1]'].includes(u.hostname)));
  } catch { return false; }
}

export function deviceOnly() {
  return readSetting('suanmin_device_only') === '1' || isStaticPagesWithoutBackend();
}

export function workspaceKey(key) {
  if (deviceOnly()) return key + ':device';
  const origin = getApiBase();
  return origin ? key + ':' + origin : key;
}

export function isStaticPagesWithoutBackend() {
  if (typeof window === 'undefined') return false;
  return import.meta.env?.VITE_STATIC_ONLY === 'true' && !getApiBase();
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
      if (deviceOnly() && !input.startsWith('/api/shares/') && !input.startsWith('/api/sync/')) {
        return Promise.reject(new Error('此功能需要连接完整服务，可在设置中切换。'));
      }
      if (base && !validEndpoint(base)) return Promise.reject(new Error('请检查服务地址。'));
      if (base) target = `${base}${input}`;
      const headers = new Headers(init.headers || {});
      if (!headers.has('X-Client-Id')) {
        headers.set('X-Client-Id', getClientId());
      }
      return origFetch(target, { redirect: 'error', ...init, headers });
    }
    return origFetch(input, init);
  };
}
