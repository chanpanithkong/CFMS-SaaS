import { canStore } from './store';

const base = process.env.NEXT_PUBLIC_BASE_PATH ?? '';

/** Keeps the app itself on the tablet (public/sw.js), so it opens without internet. */
export function keepApp() {
  if (process.env.NODE_ENV !== 'production' || !canStore() || !('serviceWorker' in navigator)) return;
  navigator.serviceWorker
    .register(`${base}/sw.js`, { scope: base || '/', updateViaCache: 'none' })
    .then(() => navigator.serviceWorker.ready)
    .then((app) => {
      // The first visit loaded its files before the worker was there
      const files = performance.getEntriesByType('resource').map((r) => new URL(r.name)).filter((u) => u.origin === location.origin && u.pathname.includes('/_next/static/')).map((u) => u.pathname);
      app.active?.postMessage({ keep: [...new Set(files)] });
    })
    .catch(() => {});
}
