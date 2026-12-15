/* 花合わせ2026：ホーム画面に追加（インストール）できるようにするための、最小のサービスワーカー。
   何も保存せず、同じサイトの読み込みをそのまま通すだけ（いつも最新版が読み込まれる）。 */
self.addEventListener("install",()=>self.skipWaiting());
self.addEventListener("activate",e=>e.waitUntil(self.clients.claim()));
self.addEventListener("fetch",e=>{
  const r=e.request;
  if(r.method!=="GET"||new URL(r.url).origin!==self.location.origin)return;
  e.respondWith(fetch(r));
});
