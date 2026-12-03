// Çevrimdışı çalışma: uygulama dosyalarını önbelleğe alır.
const SURUM = 'prompt-uretim-v5';
const DOSYALAR = ['./', 'index.html', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-maskable-512.png', 'apple-touch-icon.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(SURUM).then(c => c.addAll(DOSYALAR)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== SURUM).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  // Sayfa: önce ağ (güncel sürüm), ağ yoksa önbellek
  if (req.mode === 'navigate') {
    e.respondWith(fetch(req).then(r => {
      const kopya = r.clone();
      caches.open(SURUM).then(c => c.put('index.html', kopya));
      return r;
    }).catch(() => caches.match('index.html')));
    return;
  }
  // Uygulama dosyaları ve Google Fonts: önce önbellek, sonra ağ
  if (url.origin === location.origin || /fonts\.(googleapis|gstatic)\.com$/.test(url.hostname)) {
    e.respondWith(caches.match(req).then(h => h || fetch(req).then(r => {
      if (r.ok || r.type === 'opaque') { const kopya = r.clone(); caches.open(SURUM).then(c => c.put(req, kopya)); }
      return r;
    })));
  }
});
