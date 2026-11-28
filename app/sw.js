/* MedAtlas OS — Offline-First Service Worker */
'use strict';

const SHELL_CACHE = 'medatlas-shell-v2';
const PACK_CACHE = 'medatlas-packs-v2';
const MEDIA_CACHE = 'medatlas-media-v2';
const ACTIVE_CACHES = new Set([SHELL_CACHE, PACK_CACHE, MEDIA_CACHE]);

const PRECACHE_URLS = [
  './',
  './index.html',
  './manifest.webmanifest',
  './css/medatlas_design_system.css',
  './js/app.js',
  './js/storage.js',
  './js/pack_manager.js',
  './js/map_view.js',
  './js/study_view.js',
  './js/analytics_view.js',
  './js/fsrs.js',
  './js/graph.js',
  './js/decision_tree.js',
  './js/search.js',
  './packs/catalog.json',
  './icons/icon-192.svg',
  './icons/icon-512.svg'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(SHELL_CACHE).then(async (cache) => {
      await Promise.allSettled(
        PRECACHE_URLS.map((url) =>
          cache.add(url).catch(() => null)
        )
      );
    }).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((k) => !ACTIVE_CACHES.has(k))
          .map((k) => caches.delete(k))
      )
    ).then(() => self.clients.claim())
  );
});

function isGoogleFontRequest(url) {
  return (
    url.hostname === 'fonts.googleapis.com' ||
    url.hostname === 'fonts.gstatic.com'
  );
}

function isApiRequest(url) {
  return url.pathname.startsWith('/api/') || url.pathname === '/api';
}

function isCatalogRequest(url) {
  return url.pathname.endsWith('/packs/catalog.json') || url.pathname === '/packs/catalog.json';
}

function isPackBundleRequest(url) {
  return (
    url.pathname.includes('/packs/') &&
    (url.pathname.endsWith('.pack.json') ||
      url.pathname.endsWith('.pack.json.gz') ||
      url.pathname.endsWith('.media.manifest.json'))
  );
}

async function handleGoogleFonts(request, url) {
  const cache = await caches.open(SHELL_CACHE);
  const cached = await cache.match(request);
  if (cached) return cached;
  try {
    const res = await fetch(request);
    if (res && res.ok) {
      cache.put(request, res.clone()).catch(() => {});
    }
    return res;
  } catch (_err) {
    if (url.hostname === 'fonts.googleapis.com') {
      return new Response('', {
        status: 200,
        headers: { 'Content-Type': 'text/css; charset=utf-8' }
      });
    }
    return new Response('', { status: 204 });
  }
}

async function handleSearchApi(request, url) {
  const offlinePayload = () =>
    new Response(
      JSON.stringify({
        query: url.searchParams.get('q') || '',
        offline: true,
        db_ready: false,
        results: []
      }),
      {
        status: 200,
        headers: {
          'Content-Type': 'application/json; charset=utf-8',
          'Cache-Control': 'no-store'
        }
      }
    );
  try {
    const res = await fetch(request);
    if (!res || !res.ok) {
      return offlinePayload();
    }
    const ct = res.headers.get('content-type') || '';
    if (!ct.includes('application/json')) {
      return offlinePayload();
    }
    return res;
  } catch (_err) {
    return offlinePayload();
  }
}

async function handleHealthApi(request) {
  const offlinePayload = () =>
    new Response(
      JSON.stringify({
        ok: false,
        offline: true,
        db_ready: false
      }),
      {
        status: 200,
        headers: {
          'Content-Type': 'application/json; charset=utf-8',
          'Cache-Control': 'no-store'
        }
      }
    );
  try {
    const res = await fetch(request);
    if (!res || !res.ok) {
      return offlinePayload();
    }
    const ct = res.headers.get('content-type') || '';
    if (!ct.includes('application/json')) {
      return offlinePayload();
    }
    return res;
  } catch (_err) {
    return offlinePayload();
  }
}

async function handleGenericApi(request) {
  const offlinePayload = () =>
    new Response(
      JSON.stringify({
        ok: false,
        offline: true,
        concepts: [],
        related_mcqs: [],
        results: []
      }),
      {
        status: 200,
        headers: {
          'Content-Type': 'application/json; charset=utf-8',
          'Cache-Control': 'no-store'
        }
      }
    );
  try {
    const res = await fetch(request);
    if (!res || !res.ok) {
      return offlinePayload();
    }
    return res;
  } catch (_err) {
    return offlinePayload();
  }
}

async function networkFirstWithCache(request, cacheName, fallbackBodyFn) {
  const cache = await caches.open(cacheName);
  try {
    const res = await fetch(request);
    if (res && res.ok) {
      cache.put(request, res.clone()).catch(() => {});
      return res;
    }
    const cached = (await cache.match(request)) || (await caches.match(request));
    if (cached) return cached;
    if (fallbackBodyFn) return fallbackBodyFn();
    return res;
  } catch (_err) {
    const cached = (await cache.match(request)) || (await caches.match(request));
    if (cached) return cached;
    if (request.mode === 'navigate') {
      const shellFallback = (await cache.match('./index.html')) || (await caches.match('./index.html'));
      if (shellFallback) return shellFallback;
    }
    if (fallbackBodyFn) return fallbackBodyFn();
    return new Response('Offline', { status: 503, statusText: 'Offline' });
  }
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (!request || request.method !== 'GET') return;

  const url = new URL(request.url);

  if (isGoogleFontRequest(url)) {
    event.respondWith(handleGoogleFonts(request, url));
    return;
  }

  // Strictly exclude all /api/* routes from Cache Storage
  if (url.origin === self.location.origin && isApiRequest(url)) {
    if (url.pathname.endsWith('/api/search')) {
      event.respondWith(handleSearchApi(request, url));
    } else if (url.pathname.endsWith('/api/health')) {
      event.respondWith(handleHealthApi(request));
    } else {
      event.respondWith(handleGenericApi(request));
    }
    return;
  }

  if (url.origin === self.location.origin && isCatalogRequest(url)) {
    event.respondWith(
      networkFirstWithCache(request, PACK_CACHE, () =>
        new Response(
          JSON.stringify({ catalog_version: '1.0.0', offline: true, subjects: [] }),
          { status: 200, headers: { 'Content-Type': 'application/json; charset=utf-8' } }
        )
      )
    );
    return;
  }

  if (url.origin === self.location.origin && isPackBundleRequest(url)) {
    event.respondWith(networkFirstWithCache(request, PACK_CACHE));
    return;
  }

  if (url.origin === self.location.origin) {
    event.respondWith(networkFirstWithCache(request, SHELL_CACHE));
    return;
  }

  // External media (Tier 2 / Tier 3 cached assets)
  event.respondWith(
    caches.open(MEDIA_CACHE).then(async (cache) => {
      const cached = await cache.match(request);
      if (cached) return cached;
      try {
        return await fetch(request);
      } catch (_err) {
        return new Response('', { status: 504, statusText: 'Offline' });
      }
    })
  );
});
