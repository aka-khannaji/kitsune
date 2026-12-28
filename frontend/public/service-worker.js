/* Kitsune's service worker.
 *
 * Three jobs, in the order they matter on a phone:
 *   1. the app shell is cached at install, so a cold open on a bad connection
 *      paints the page instead of a browser error;
 *   2. catalogue and airing responses are served stale-while-revalidate, so a
 *      second visit is instant and still updates in the background;
 *   3. Ask Kitsune is network-first and never cached - an AI answer that was
 *      true for the last question is worse than no answer at all.
 *
 * The version below and the precache list under it are filled in at build
 * time (see vite.config.js). The version comes from the bundle, so every
 * deploy gets new cache names and the old ones are deleted on activate.
 */

// Bumped when the worker itself changes in a way worth noting.
const WORKER_REVISION = 2;
const VERSION = "__BUILD_HASH__";
const PRECACHE = __PRECACHE__;

const SHELL = `kitsune-shell-${VERSION}`;
const DATA = `kitsune-data-${VERSION}`;
const MEDIA = `kitsune-media-${VERSION}`;

const DATA_LIMIT = 80; // catalogue responses kept
const MEDIA_LIMIT = 160; // posters and banners kept
const NAV_TIMEOUT = 3500; // ms before a navigation falls back to the cache

const OFFLINE_HTML = `<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kitsune is offline</title>
<style>
  :root { color-scheme: dark; }
  body { margin: 0; min-height: 100vh; display: grid; place-items: center; padding: 24px;
         background: #0a0a0f; color: #f6f1e8;
         font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
  .card { max-width: 34rem; }
  h1 { font-size: 1.4rem; margin: 0 0 10px; }
  p { color: #969cab; line-height: 1.55; margin: 0 0 10px; }
  a { color: #ff8a3d; }
</style></head>
<body><div class="card">
  <h1>Kitsune is offline</h1>
  <p>This page was not saved for offline use, so there is nothing to show. Pages you have already opened still work, and the catalogue comes back as soon as you have a connection.</p>
  <p>Ask Kitsune always needs a connection: it reads the catalogue live.</p>
</div></body></html>`;

self.addEventListener("install", (event) => {
  event.waitUntil(
    (async () => {
      const cache = await caches.open(SHELL);
      // One entry at a time: a single 404 must not fail the whole install.
      await Promise.all(
        PRECACHE.map(async (url) => {
          try {
            await cache.add(new Request(url, { cache: "reload" }));
          } catch (error) {
            // A missing optional asset is not worth failing the install for.
          }
        })
      );
    })()
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      const keep = new Set([SHELL, DATA, MEDIA]);
      const names = await caches.keys();
      await Promise.all(names.filter((name) => !keep.has(name)).map((name) => caches.delete(name)));
      await self.clients.claim();
    })()
  );
});

// The page asks for this when the person taps "Reload" on the update notice.
self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") self.skipWaiting();
});

async function trim(cacheName, limit) {
  const cache = await caches.open(cacheName);
  const keys = await cache.keys();
  if (keys.length <= limit) return;
  await Promise.all(keys.slice(0, keys.length - limit).map((key) => cache.delete(key)));
}

// A signed-in request carries a token, and its response is about one person:
// it must never be stored and handed to the next request.
function isPrivate(request) {
  return request.headers.has("authorization");
}

function offlineJson(message) {
  return new Response(JSON.stringify({ detail: message }), {
    status: 503,
    headers: { "Content-Type": "application/json" },
  });
}

async function navigationResponse(request) {
  const cache = await caches.open(SHELL);
  try {
    const response = await Promise.race([
      fetch(request),
      new Promise((resolve, reject) => setTimeout(() => reject(new Error("slow")), NAV_TIMEOUT)),
    ]);
    if (response && response.ok) {
      cache.put("/", response.clone());
    }
    return response;
  } catch (error) {
    const cached =
      (await cache.match(request)) || (await cache.match("/")) || (await cache.match("/index.html"));
    return (
      cached ||
      new Response(OFFLINE_HTML, { headers: { "Content-Type": "text/html; charset=utf-8" } })
    );
  }
}

async function askResponse(request) {
  try {
    return await fetch(request);
  } catch (error) {
    return offlineJson(
      "Ask Kitsune needs a connection: it reads the catalogue live, so it cannot answer offline."
    );
  }
}

async function staleWhileRevalidate(event, request) {
  const cache = await caches.open(DATA);
  const cached = await cache.match(request);
  const update = fetch(request)
    .then(async (response) => {
      if (response && response.ok) {
        await cache.put(request, response.clone());
        await trim(DATA, DATA_LIMIT);
      }
      return response;
    })
    .catch(() => null);
  if (cached) {
    event.waitUntil(update);
    return cached;
  }
  const fresh = await update;
  return fresh || offlineJson("You are offline, and this page has not been saved yet.");
}

async function cacheFirst(cacheName, request, store) {
  const cache = await caches.open(cacheName);
  const cached = await cache.match(request);
  if (cached) return cached;
  try {
    const response = await fetch(request);
    if (response && response.ok && store) {
      await cache.put(request, response.clone());
      await trim(cacheName, MEDIA_LIMIT);
    }
    return response;
  } catch (error) {
    return new Response("", { status: 504 });
  }
}

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);

  // Same origin only, and only the requests this worker has an opinion about.
  if (url.origin !== self.location.origin) return;
  if (request.method !== "GET" && !url.pathname.startsWith("/api/assistant/")) return;

  if (request.mode === "navigate") {
    event.respondWith(navigationResponse(request));
    return;
  }
  if (url.pathname.startsWith("/api/assistant/")) {
    event.respondWith(askResponse(request));
    return;
  }
  if (isPrivate(request)) return; // signed-in data: straight to the network
  if (url.pathname.startsWith("/api/catalog/")) {
    event.respondWith(staleWhileRevalidate(event, request));
    return;
  }
  if (url.pathname.startsWith("/media/")) {
    event.respondWith(cacheFirst(MEDIA, request, true));
    return;
  }
  if (url.pathname.startsWith("/assets/") || url.pathname.startsWith("/icons/")) {
    event.respondWith(cacheFirst(SHELL, request, false));
  }
});
