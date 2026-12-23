// Service worker: caches the app shell so the app opens instantly and offline.
// Never caches /api (private data, and Access must see every API request).
// Bump VERSION whenever a shell file changes.

const VERSION = "ingest-shell-v5";
// "/" and not "/index.html": the assets server redirects /index.html to /, and a redirected response cannot be
// used to answer a navigation (the app would not open offline).
const SHELL = [
  "/",
  "/app.js",
  "/api.js",
  "/share.js",
  "/styles.css",
  "/manifest.webmanifest",
  "/icons/icon-192.png",
  "/icons/icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(VERSION).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== VERSION).map((key) => caches.delete(key))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== self.location.origin || url.pathname.startsWith("/api/")) {
    return; // straight to the network
  }

  // A video shared from Android (ADR-0023): the cached page first, so that it is kept on the phone before the network or
  // the login can lose it.
  if (event.request.mode === "navigate" && ["url", "text", "title"].some((name) => url.searchParams.has(name))) {
    event.respondWith(caches.match("/").then((cached) => cached ?? fetch(event.request)));
    return;
  }

  // Navigations: network first, so an expired Access session redirects to the login page.
  // Offline: the cached shell.
  if (event.request.mode === "navigate") {
    event.respondWith(fetch(event.request).catch(() => caches.match("/")));
    return;
  }

  // Shell files: cached copy at once, refreshed in the background.
  event.respondWith(
    caches.open(VERSION).then(async (cache) => {
      const cached = await cache.match(event.request);
      const fresh = fetch(event.request)
        .then((response) => {
          if (response.ok && response.type === "basic") cache.put(event.request, response.clone());
          return response;
        })
        .catch(() => cached);
      return cached ?? fresh;
    }),
  );
});
