// Nexus service worker {{ version }}: makes the site installable, keeps the look (CSS, fonts, scripts)
// for fast starts, shows a page when you're offline, and shows push notifications.
// Pages and data are never cached: they're private and always loaded fresh.
const CACHE = 'Nexus-{{ version }}';
const DAY = 'Nexus-matchday';                            // 5.69: kept across versions, emptied on logout
const MATCHDAY = /^\/teams\/\d+\/(match|strats\/cards)$|^\/profiles\/\d+\/(trainer|callouts|strafe|peek)$/;   // 5.84: practice offline too
const SHELL = ['/offline', '/static/app.css?v={{ version }}', '/static/ui.js?v={{ version }}',
               '/static/fonts/archivo-latin.woff2', '/static/icons/icon-192.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE && k !== DAY).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin) return;
  if (url.pathname.startsWith('/static/')) {             // look & fonts: cache first, refresh in the background
    e.respondWith(caches.open(CACHE).then(async c => {
      const hit = await c.match(req);
      const net = fetch(req).then(r => { if (r.ok) c.put(req, r.clone()); return r; }).catch(() => hit);
      return hit || net;
    }));
    return;
  }
  // 5.69: match day offline: the match screen and the call cards are kept on this device when opened, and shown
  // from there only when there's no connection (always fresh when online). Logging out empties it.
  if (req.mode === 'navigate' && MATCHDAY.test(url.pathname)) {
    e.respondWith(fetch(req).then(r => {
      if (r.ok && !r.redirected) caches.open(DAY).then(c => c.put(req, r.clone()));
      return r;
    }).catch(() => caches.open(DAY).then(c => c.match(req)).then(hit => hit || caches.match('/offline'))));
    return;
  }
  if (req.mode === 'navigate') {                         // pages: always from the server, a notice when offline
    e.respondWith(fetch(req).catch(() => caches.match('/offline')));
  }
});
self.addEventListener('message', e => {                  // 5.69: logged out: forget the match-day pages
  if (e.data === 'logout') e.waitUntil(caches.delete(DAY));
});
self.addEventListener('push', e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (err) { d = {title: 'Nexus', body: e.data ? e.data.text() : ''}; }
  e.waitUntil(self.registration.showNotification(d.title || 'Nexus', {
    body: d.body || '', tag: d.tag || 'Nexus', renotify: true,
    icon: '/static/icons/icon-192.png', badge: '/static/icons/icon-192.png', data: {url: d.url || '/', act: d.act || null},
    actions: (d.actions || []).slice(0, 3)}));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  // 5.53: a button on the notification (Yes / Maybe / No): send it, and say so, without opening Nexus
  const act = e.notification.data && e.notification.data.act;
  if (e.action && act && act.url && act.url.startsWith('/')) {
    e.waitUntil(fetch(act.url, {method: 'POST', credentials: 'include', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({...act, url: undefined, state: e.action})})
      .then(r => self.registration.showNotification(r.ok ? (act.ok || 'Saved') : (act.fail || 'Not saved: open Nexus'),
        {tag: e.notification.tag, body: r.ok ? '' : '', icon: '/static/icons/icon-192.png'}))
      .catch(() => {}));
    return;
  }
  const url = new URL((e.notification.data && e.notification.data.url) || '/', location.origin).href;
  e.waitUntil(self.clients.matchAll({type: 'window', includeUncontrolled: true}).then(list => {
    for (const c of list) { if (c.url === url && 'focus' in c) return c.focus(); }
    for (const c of list) { if ('navigate' in c) return c.navigate(url).then(x => x && x.focus()); }
    return self.clients.openWindow(url);
  }));
});
