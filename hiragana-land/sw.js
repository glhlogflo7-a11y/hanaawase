/* ひらがなランド：電波なしでも ひらけるように する サービスワーカー（1218-22 ひ30）
   ・はたらくのは hiragana-land/ の 中だけ（花合わせの sw.js には さわらない）
   ・ページ（index.html）は ネットを さきに みる。ネットが ない／おそい ときは しまった版で ひらく
   ・字の形・アイコンは しまった ものを さきに つかう
   ・新しい版を 出す ときは、下の VERSION を index.html の VERSION と おなじに かえる（かえないと 新しい しまい場所に ならない） */
const VERSION="1218-27";
const CACHE="hiragana-land-"+VERSION;
const SCOPE=new URL("./",self.location.href).href;
const PAGE=SCOPE+"index.html";
const CORE=["./","./index.html","./manifest.webmanifest","./icon-192.png","./icon-512.png","./icon-maskable-512.png",
  "./fonts/klee-one-600.woff2","./fonts/zen-maru-500.woff2","./fonts/zen-maru-700.woff2",
  /* 1218-27 ひ35: イラストの絵（Ver.2.0.0 の絵・WebP） */
  "./img/m-book.webp","./img/m-quiz.webp","./img/m-table.webp","./img/m-trace.webp","./img/m-weak.webp","./img/m-whack.webp","./img/w-3044.webp","./img/w-3046.webp","./img/w-304a.webp","./img/w-304d.webp","./img/w-3059.webp","./img/w-306a.webp","./img/w-306b.webp","./img/w-306c.webp","./img/w-306d.webp","./img/w-306f.webp","./img/w-3078.webp","./img/w-307b.webp","./img/w-3080.webp","./img/w-3081.webp","./img/w-3082.webp","./img/w-3084.webp","./img/w-3086.webp","./img/w-308a.webp","./img/w-308c.webp","./img/w-308d.webp","./img/w-308f.webp"];
const NET_WAIT=3500;

self.addEventListener("install",e=>{
  e.waitUntil(caches.open(CACHE)
    .then(c=>c.addAll(CORE.map(u=>new Request(new URL(u,SCOPE).href,{cache:"reload"}))))
    .then(()=>self.skipWaiting()));
});
self.addEventListener("activate",e=>{
  e.waitUntil(caches.keys()
    .then(ks=>Promise.all(ks.filter(k=>k.indexOf("hiragana-land-")===0&&k!==CACHE).map(k=>caches.delete(k))))
    .then(()=>self.clients.claim()));
});
function isPage(req,url){
  if(req.mode==="navigate")return true;
  return url.href.split("?")[0].split("#")[0]===SCOPE||url.pathname.endsWith("/index.html");
}
function pageKey(url){
  const base=url.href.split("?")[0].split("#")[0];
  return (base===SCOPE||base===PAGE)?PAGE:base;
}
self.addEventListener("fetch",e=>{
  const req=e.request;
  if(req.method!=="GET")return;
  let url;try{url=new URL(req.url);}catch(_){return;}
  if(url.origin!==self.location.origin||url.href.indexOf(SCOPE)!==0)return;
  if(url.pathname.endsWith("/sw.js"))return;
  if(isPage(req,url)){
    const key=pageKey(url);
    const net=fetch(req).then(res=>{
      if(res&&res.ok){const cp=res.clone();caches.open(CACHE).then(c=>c.put(key,cp)).catch(()=>{});}
      return res;
    });
    e.waitUntil(net.then(()=>{},()=>{}));
    const wait=new Promise(r=>setTimeout(()=>r(null),NET_WAIT));
    e.respondWith(Promise.race([net.catch(()=>null),wait]).then(res=>{
      if(res)return res;
      return caches.match(key,{ignoreSearch:true}).then(c=>c||caches.match(PAGE)).then(c=>c||net);
    }));
    return;
  }
  e.respondWith(caches.match(req).then(c=>c||fetch(req).then(res=>{
    if(res&&res.ok&&res.type==="basic"){const cp=res.clone();caches.open(CACHE).then(ca=>ca.put(req,cp)).catch(()=>{});}
    return res;
  })));
});
