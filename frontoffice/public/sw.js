/*
 * Keeps the front office on the tablet, so it opens without internet (FR-189).
 * Only the page and its own files are kept here. Nothing of the server's data: see src/lib/offline/store.ts for that.
 */
const SHELL = new URL(self.registration.scope).pathname;
const CACHE = 'cfms-fo-shell';
const STATIC = '/_next/static/';
const LIST = `${SHELL.replace(/\/$/, '')}/__files`;
const PAGE_WAIT_MS = 4000;

const open = () => caches.open(CACHE);

async function keepFiles(paths) {
  const cache = await open();
  await Promise.all(
    paths.map(async (path) => {
      if (await cache.match(path)) return;
      const res = await fetch(path);
      if (!res.ok) throw new Error(path);
      await cache.put(path, res);
    }),
  );
}

/** The page is replaced only once all its files are here, so the kept app is always complete. */
async function keepPage(res) {
  const html = await res.clone().text();
  const files = [...new Set([...html.matchAll(/[\w/.-]*\/_next\/static\/[\w/.~-]+\.(?:js|css|woff2)/g)].map((m) => m[0]))].filter((p) => p.startsWith('/'));
  await keepFiles(files);
  const cache = await open();
  const fonts = (await Promise.all(files.filter((f) => f.endsWith('.css')).map(async (f) => [...(await (await cache.match(f)).text()).matchAll(/url\(["']?([^"')]+\.woff2)/g)].map((m) => new URL(m[1], new URL(f, location.origin)).pathname)))).flat();
  await keepFiles([...new Set(fonts)]);
  await cache.put(SHELL, res);

  // The files of this version and of the one before stay, older ones go
  const now = [...files, ...fonts];
  const before = await cache.match(LIST).then((r) => (r ? r.json() : { now: [], old: [] }));
  const same = before.now.length === now.length && before.now.every((f) => now.includes(f));
  const list = same ? before : { now, old: before.now };
  await cache.put(LIST, new Response(JSON.stringify(list)));
  if (!same && before.old.length) await Promise.all(before.old.filter((f) => !now.includes(f) && !list.old.includes(f)).map((f) => cache.delete(f)));
}

async function page(event) {
  const loading = fetch(event.request);
  event.waitUntil(loading.then((res) => (res.ok && !res.redirected ? keepPage(res.clone()) : undefined)).catch(() => {}));
  const kept = async () => (await open()).match(SHELL);
  try {
    const res = await Promise.race([loading, new Promise((_, no) => setTimeout(() => no(new Error('slow')), PAGE_WAIT_MS))]);
    // A gateway that cannot reach the app counts as no connection
    return res.status >= 502 ? ((await kept()) ?? res) : res;
  } catch {
    return (await kept()) ?? loading;
  }
}

async function file(request) {
  const cache = await open();
  const known = await cache.match(request, { ignoreSearch: true });
  if (known) return known;
  const res = await fetch(request);
  if (res.ok) await cache.put(new URL(request.url).pathname, res.clone());
  return res;
}

self.addEventListener('install', (event) => {
  self.skipWaiting();
  event.waitUntil(fetch(SHELL, { cache: 'no-store' }).then((res) => (res.ok ? keepPage(res) : undefined)));
});
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()));
self.addEventListener('message', (event) => {
  const files = (event.data?.keep ?? []).filter((f) => typeof f === 'string' && f.startsWith('/') && f.includes(STATIC));
  event.waitUntil(keepFiles(files).catch(() => {}));
});
self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== location.origin) return;
  // Only the staff app; the customer screen always needs the server
  if (request.mode === 'navigate' && url.pathname.replace(/\/$/, '') === SHELL.replace(/\/$/, '')) event.respondWith(page(event));
  else if (url.pathname.includes(STATIC) || /\/icon[\w-]*\.(png|svg)$/.test(url.pathname)) event.respondWith(file(request));
});
