// Blackpide app shell for offline use. Always asks the network first and bypasses the browser's
// HTTP cache, so a new version reaches the phone on the next open. Encrypted data is fetched by the page.
const CACHE = "blackpide-v12";
const SHELL = ["./", "./manifest.webmanifest", "./logo.png", "./lib/atkinson-latin.woff2", "./lib/atkinson-latin-ext.woff2", "./icon-180.png", "./icon-192.png", "./icon-512.png"];
self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => Promise.all(SHELL.map(u => fetch(new Request(u, { cache: "reload" })).then(r => c.put(u, r)).catch(() => {})))).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE && k !== "bp-docs").map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || !u.pathname.startsWith("/blackpide/")) return;
  if (/\.(enc|bin)$/.test(u.pathname) || u.pathname.endsWith("version.txt")) return;
  const isPage = e.request.mode === "navigate" || u.pathname.endsWith("/") || u.pathname.endsWith(".html");
  const net = fetch(isPage ? new Request(u.origin + u.pathname, { cache: "no-store" }) : e.request);
  e.respondWith(net.then(r => { if (r.ok) { const copy = r.clone(); caches.open(CACHE).then(c => c.put(isPage ? "./" : e.request, copy)); } return r; })
    .catch(() => caches.match(isPage ? "./" : e.request, { ignoreSearch: true }).then(r => r || caches.match("./"))));
});
