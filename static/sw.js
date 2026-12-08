// FondPeace Studio — Lightweight PWA Service Worker (Never Caches Stale UI HTML/CSS/JS)
const CACHE_NAME = 'fondpeace-studio-v22-nocache';
const ICON_ASSETS = [
  '/static/icon-192.png',
  '/static/icon-512.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.all(
        ICON_ASSETS.map((url) => cache.add(new Request(url, { cache: 'reload' })).catch(() => {}))
      )
    )
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys.map((key) => (key !== CACHE_NAME ? caches.delete(key) : Promise.resolve()))
      )
    ).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') {
    return;
  }
  const url = new URL(event.request.url);
  // Only handle same-origin icon fallback; let HTML, JS, CSS, APIs, and /output/ videos go directly to server
  if (url.origin === self.location.origin && (url.pathname === '/static/icon-192.png' || url.pathname === '/static/icon-512.png')) {
    event.respondWith(
      fetch(event.request).catch(() => caches.match(event.request))
    );
  }
});
