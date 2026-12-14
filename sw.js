// ナンバーズ4予想マシン service worker
// - ページ本体（HTML・manifest・アイコン）: キャッシュ優先
// - data/*.json: ネットワーク優先。失敗したらキャッシュ（x-n4-cache: 1 を付けて返す）
// - キャッシュ名にバージョンを入れる。デプロイ時に __BUILD__ がコミットIDに置き換わるので、
//   デプロイのたびに新しいキャッシュになり、古いキャッシュは activate で消す。
const VERSION = 'v1-__BUILD__';
const SHELL = 'n4-shell-' + VERSION;
const DATA = 'n4-data-' + VERSION;
const FONTS = 'n4-fonts-v1';
const SHELL_FILES = ['./', 'index.html', 'engine.js', 'manifest.webmanifest', 'icons/icon-192.png', 'icons/icon-512.png', 'icons/apple-touch-icon.png'];

self.addEventListener('install', e => {
  e.waitUntil((async () => {
    const c = await caches.open(SHELL);
    await c.addAll(SHELL_FILES.map(u => new Request(u, {cache: 'reload'})));
    // 前のバージョンのデータを引き継いでおく（オフラインで初回起動しても表示できるように）
    for (const k of await caches.keys()) {
      if (k.startsWith('n4-data-') && k !== DATA) {
        const old = await caches.open(k), now = await caches.open(DATA);
        for (const req of await old.keys()) { const r = await old.match(req); if (r) await now.put(req, r); }
      }
    }
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    const keep = [SHELL, DATA, FONTS];
    for (const k of await caches.keys()) if (k.startsWith('n4-') && !keep.includes(k)) await caches.delete(k);
    await self.clients.claim();
  })());
});

const markCached = r => {
  const h = new Headers(r.headers); h.set('x-n4-cache', '1');
  return new Response(r.body, {status: r.status, statusText: r.statusText, headers: h});
};

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  // 当せん番号データ: ネットワーク優先
  if (url.origin === location.origin && /\/data\/[^/]+\.json$/.test(url.pathname)) {
    e.respondWith((async () => {
      const c = await caches.open(DATA);
      try {
        const res = await fetch(req);
        if (res.ok) { await c.put(url.pathname, res.clone()); return res; }
        throw new Error('HTTP ' + res.status);
      } catch (err) {
        const hit = await c.match(url.pathname);
        if (hit) return markCached(hit);
        throw err;
      }
    })());
    return;
  }

  // Googleフォント: キャッシュ優先（無くても system-ui で表示できる）
  if (url.host === 'fonts.googleapis.com' || url.host === 'fonts.gstatic.com') {
    e.respondWith((async () => {
      const c = await caches.open(FONTS);
      const hit = await c.match(req);
      if (hit) return hit;
      const res = await fetch(req);
      if (res.ok || res.type === 'opaque') c.put(req, res.clone());
      return res;
    })());
    return;
  }

  // ページ本体: キャッシュ優先
  if (url.origin === location.origin) {
    e.respondWith((async () => {
      const c = await caches.open(SHELL);
      const hit = await c.match(req, {ignoreSearch: true}) || (req.mode === 'navigate' ? await c.match('index.html') : null);
      if (hit) return hit;
      const res = await fetch(req);
      if (res.ok && SHELL_FILES.some(f => url.pathname.endsWith('/' + f.replace('./', '')))) c.put(req, res.clone());
      return res;
    })());
  }
});
