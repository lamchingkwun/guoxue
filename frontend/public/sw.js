// The production build replaces both values. Only public, immutable build
// outputs enter Cache Storage. A request can never add a cache key.
const revision = '__BUILD_REVISION__';
const resources = /* BUILD_RESOURCES */ [];
const scope = self.registration.scope;
const prefix = 'suanmin-static:' + scope + ':';
const current = prefix + revision;
const allowed = new Set(resources.map(([path]) => new URL(path, scope).href));

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    if (!resources.length) throw new Error('Run the static page generator after Vite.');
    const cache = await caches.open(current);
    await cache.addAll(resources.map(([path, integrity]) => new Request(new URL(path, scope), {
      cache: 'reload', credentials: 'omit', redirect: 'error', integrity,
    })));
  })());
});

self.addEventListener('message', (event) => {
  if (event.data?.type === 'ACTIVATE') event.waitUntil(self.skipWaiting());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(key => key.startsWith(prefix) && key !== current)
      .map(key => caches.delete(key)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET' || !request.url.startsWith(scope)
      || request.headers.has('Authorization') || request.headers.has('X-Client-Id')) return;
  const url = new URL(request.url);
  if (url.search) return;
  if (request.mode === 'navigate') {
    if (url.pathname.endsWith('/index.html')) url.pathname = url.pathname.slice(0, -10);
    if (!url.pathname.endsWith('/')) url.pathname += '/';
  }
  url.hash = '';
  if (!allowed.has(url.href)) return;
  event.respondWith((async () => {
    const cached = await caches.match(url.href, { cacheName: current });
    return cached || fetch(request);
  })());
});
