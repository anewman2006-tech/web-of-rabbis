/* Our Mesorah service worker — offline + auto-updates.
   Bump VERSION on each deploy (version.json check also prompts refresh). */
const VERSION = '2026-12-20-223634';
const SHELL = 'our-mesorah-shell-' + VERSION;
const DATA = 'our-mesorah-data-' + VERSION;
const IMG = 'our-mesorah-images-v1';
const PRECACHE = [
  '/', '/index.html', '/manifest.webmanifest',
  '/data.json', '/notes.json', '/notes-he.json', '/images.json', '/d3.min.js',
  '/icons/icon-192.png', '/icons/icon-512.png',
  '/icons/icon-maskable-512.png', '/icons/apple-touch-icon.png'
];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(SHELL).then(c => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys().then(keys => Promise.all(
      keys.filter(k => k.startsWith('our-mesorah-') && ![SHELL, DATA, IMG].includes(k))
          .map(k => caches.delete(k))
    )).then(() => self.clients.claim())
  );
});

self.addEventListener('message', e => {
  if (e.data === 'skipWaiting') self.skipWaiting();
});

function staleWhileRevalidate(req, cacheName) {
  return caches.open(cacheName).then(cache =>
    cache.match(req).then(cached => {
      const network = fetch(req).then(res => {
        if (res && res.ok) cache.put(req, res.clone());
        return res;
      }).catch(() => cached);
      return cached || network;
    })
  );
}

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET') return;

  // version.json: always network (update check), fall back to cache offline
  if (url.pathname.endsWith('/version.json')) {
    e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
    return;
  }
  // Same-origin app shell + data: stale-while-revalidate (instant + fresh next open)
  if (url.origin === location.origin) {
    const isData = /\/(data|notes|notes-he|images)\.json$/.test(url.pathname);
    e.respondWith(staleWhileRevalidate(e.request, isData ? DATA : SHELL));
    return;
  }
  // Cross-origin images (Wikimedia portraits): cache-first
  if (e.request.destination === 'image') {
    e.respondWith(
      caches.open(IMG).then(cache => cache.match(e.request).then(cached =>
        cached || fetch(e.request).then(res => {
          if (res && (res.ok || res.type === 'opaque')) cache.put(e.request, res.clone());
          return res;
        })
      ))
    );
  }
});
