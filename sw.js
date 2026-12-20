// Cache-first service worker: the app works offline after the first visit.
const CACHE = "snakkebrett-v15";
const SHELL = ["./", "index.html", "om.html", "manifest.webmanifest", "css/app.css",
  "js/main.js", "js/store.js", "js/speech.js", "js/board.js", "js/strip.js", "js/adult.js", "js/settingsui.js", "js/firstthen.js", "js/media.js", "js/sync.js", "js/laere.js", "js/dagtavle-store.js", "js/dagtavle-vis.js", "js/dagtavle-edit.js", "css/dagtavle.css", "data/eksempeluke.json", "skriv-ut.html", "js/skrivut.js", "data/veiledning.json",
  "icons/icon-192.png", "icons/icon-512.png", "data/standard.json", "data/hud.json", "data/lyd.json"];

self.addEventListener("install", (e) => {
  e.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    const vocab = await (await fetch("data/standard.json", { cache: "reload" })).json();
    const imgs = Object.values(vocab.symbols).map((s) => s.img);
    const hud = await (await fetch("data/hud.json", { cache: "reload" })).json();
    for (const [tone, list] of Object.entries(hud)) for (const i of list) imgs.push(i.replace("symbols/", `symbols/hud-${tone}/`));
    const lyd = await (await fetch("data/lyd.json", { cache: "reload" })).json();
    imgs.push(...Object.values(lyd));
    await cache.addAll([...SHELL, ...new Set(imgs)]);
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (e) => {
  e.waitUntil((async () => {
    for (const k of await caches.keys()) if (k !== CACHE) await caches.delete(k);
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  e.respondWith((async () => {
    const hit = await caches.match(e.request, { ignoreSearch: true });
    if (hit) return hit;
    try {
      const res = await fetch(e.request);
      if (res.ok && new URL(e.request.url).origin === location.origin) {
        (await caches.open(CACHE)).put(e.request, res.clone());
      }
      return res;
    } catch (err) {
      return (await caches.match("index.html")) || Response.error();
    }
  })());
});
