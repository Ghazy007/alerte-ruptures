/* Service worker d'Accès Santé IDF : le site reste utilisable hors connexion.
   Stratégie « réseau d'abord » : on montre toujours les données les plus récentes,
   et on se replie sur la dernière version enregistrée quand le réseau manque. */
const CACHE = "acces-sante-v2";
const ESSENTIELS = ["./", "index.html", "manifest.json", "icon-192.png",
                    "ruptures.json", "structures.json", "historique.json"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(ESSENTIELS)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", e => {
  e.waitUntil(caches.keys()
    .then(cles => Promise.all(cles.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", e => {
  if (e.request.method !== "GET") return;
  // Les fonds de carte ne sont pas mis en cache : trop volumineux.
  if (e.request.url.includes("tile.openstreetmap.org")) return;
  e.respondWith(
    fetch(e.request, { cache: "no-cache" })   // toujours vérifier la dernière version auprès du serveur
      .then(reponse => {
        const copie = reponse.clone();
        caches.open(CACHE).then(c => c.put(e.request, copie));
        return reponse;
      })
      .catch(() => caches.match(e.request, { ignoreSearch: true }))
  );
});
