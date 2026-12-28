/* ひらがなランドは /hiragana-land/ へ引っこし。古いしまい場所(hiragana-land-…)だけを片づけて、自分も終わる */
self.addEventListener("install",()=>self.skipWaiting());
self.addEventListener("activate",e=>e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k.indexOf("hiragana-land-")===0).map(k=>caches.delete(k)))).then(()=>self.registration.unregister())));
