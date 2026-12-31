// Service worker. For another site, change the two values below.
const API = 'https://api.indusdictum.com', NAME = 'Indus Dictum', V = 'v1', PAGES = 'pages-' + V, KEEP = 40;
self.addEventListener('install', e => e.waitUntil(caches.open(PAGES).then(c => c.add('/offline/')).then(() => skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(n => n !== PAGES).map(n => caches.delete(n)))).then(() => clients.claim())));
// The newest page always comes from the network. Without one, the reader gets what they opened or saved before.
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin || u.pathname.startsWith('/wp-')) return;
  const page = e.request.mode === 'navigate', file = /\.(css|js|woff2|webp|avif|svg)$/.test(u.pathname);
  if (!page && !file) return;
  e.respondWith((async () => {
    const c = await caches.open(PAGES);
    if (file) { const hit = await c.match(e.request); if (hit) return hit; }
    try {
      const r = await fetch(e.request);
      // a subscriber's page is marked "private" and is never kept here
      if (r.ok && !/private|no-store/.test(r.headers.get('Cache-Control') || '')) { const copy = r.clone(); e.waitUntil(c.put(e.request, copy).then(async () => { const k = await c.keys(); if (k.length > KEEP * 6) await Promise.all(k.slice(1, 1 + k.length - KEEP * 6).map(x => c.delete(x))); })); }
      return r;
    } catch (err) { const hit = await c.match(e.request, { ignoreSearch: page }); if (hit) return hit; if (page) return c.match('/offline/'); throw err; }
  })());
});
// The push itself is empty, so no text passes through Google, Apple or Mozilla. The words come from our own service.
self.addEventListener('push', e => e.waitUntil((async () => {
  let a = {};
  try { const r = await fetch(API + '/alerts/latest', { cache: 'no-store' }); if (r.ok) a = await r.json(); } catch {}
  await registration.showNotification(a.title || NAME, { body: a.body || 'A new piece is out.', icon: '/icons/icon-192.png', badge: '/icons/badge.png', tag: a.id || 'new', data: { url: a.url || '/' } });
})()));
self.addEventListener('notificationclick', e => { e.notification.close(); e.waitUntil(clients.matchAll({ type: 'window' }).then(w => { const u = new URL(e.notification.data.url, location.origin); if (u.origin !== location.origin) u.href = location.origin + '/'; const open = w.find(x => x.url === u.href); return open ? open.focus() : clients.openWindow(u.href); })); });
