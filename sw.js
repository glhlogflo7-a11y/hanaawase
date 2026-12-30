/* 花合わせ2026：電波なしでも遊べるようにするサービスワーカー（花54・1218-54 から）。
   ・しまうのは花合わせの物だけ（index.html・声・選んだ時のリアル3Dの絵・字の形）。同じ場所にあるほかのゲームの読みこみと しまい場所には、さわらない。
   ・index.html を変えて公開する時は、必ず python3 tools/hana_sw.py を動かして、下の VER と HASH を書きかえる（tools/check.py が ずれを見つける）。
     書きかえないと、遊ぶ人のスマホが古い版のままになる。
   ・新しい版は、全部しまい終わってから使い始める。画面の入れかえは index.html の「花54」が、タイトルにいる時だけ行う。
   ・しまった物を使わずに開きたい時は、住所の後ろに ?fresh をつける。 */
"use strict";
const VER="1218-54",HASH="19f3ddb9fc3168df";
const BASE=new URL("./",self.location).pathname,PAGE=BASE+"index.html";
const APP="hanaawase-app-",MINE=APP+VER+"-"+HASH,FONT="hanaawase-font-1",R3D="hanaawase-real3d-1";
const VOICE=["atsushi","hikoaza","nagomi","takuya","youhei"].flatMap(n=>["koi","shobu","win","yaku"].map(k=>BASE+"voice/"+n+"-"+k+".mp3"));

async function hashOf(buf){
  const d=new Uint8Array(await crypto.subtle.digest("SHA-256",buf));
  return [...d].map(b=>b.toString(16).padStart(2,"0")).join("").slice(0,16);
}
async function put(cache,path){
  const r=await fetch(path,{cache:"no-cache"});
  if(!r.ok)throw new Error(path+" "+r.status);
  await cache.put(path,r);
}
self.addEventListener("install",e=>e.waitUntil((async()=>{
  const r=await fetch(PAGE,{cache:"no-cache"});
  if(!r.ok)throw new Error("index.html "+r.status);
  const buf=await r.arrayBuffer();
  /* 公開の入れかわりの途中で、ちがう版の index.html が来た時は、しまわない（次に開いた時にやり直す） */
  if(await hashOf(buf)!==HASH)throw new Error("index.html の版がちがう");
  const c=await caches.open(MINE);
  await Promise.all(VOICE.map(v=>put(c,v).catch(()=>{}))); /* 声は、なくても遊べる */
  await c.put(PAGE,new Response(buf,{status:200,headers:{"Content-Type":"text/html; charset=utf-8"}}));
  await self.skipWaiting();
})()));
self.addEventListener("activate",e=>e.waitUntil((async()=>{
  for(const k of await caches.keys())if(k.startsWith(APP)&&k!==MINE)await caches.delete(k); /* 花合わせの古い版だけを消す */
  await self.clients.claim();
})()));

async function page(req){
  const c=await caches.open(MINE),m=await c.match(PAGE);
  if(m)return m;
  const r=await fetch(req); /* しまった物が消えていた時（スマホの掃除など）は、電波で読んで、しまい直す */
  if(r.ok&&!r.redirected){const cp=r.clone();cp.arrayBuffer().then(async b=>{if(await hashOf(b)===HASH)await c.put(PAGE,new Response(b,{status:200,headers:{"Content-Type":"text/html; charset=utf-8"}}));}).catch(()=>{});}
  return r;
}
async function keep(name,req,key){ /* しまってあれば それを、なければ読んで しまう */
  const c=await caches.open(name),m=await c.match(key);
  if(m)return m;
  const r=await fetch(req);
  if(r.ok&&r.status===200)c.put(key,r.clone()).catch(()=>{});
  return r;
}
const cors=u=>new Request(u,{mode:"cors",credentials:"omit"});
async function fontCss(url){ /* 字の形の一覧は、しまった物をすぐ使い、裏で新しくする */
  const c=await caches.open(FONT),m=await c.match(url);
  const net=fetch(cors(url)).then(r=>{if(r.ok)c.put(url,r.clone()).catch(()=>{});return r;});
  if(m){net.catch(()=>{});return m;}
  return net;
}
self.addEventListener("fetch",e=>{
  const r=e.request;if(r.method!=="GET")return;
  const u=new URL(r.url);
  if(u.origin===self.location.origin){
    if(r.mode==="navigate"){
      if((u.pathname===BASE||u.pathname===PAGE)&&!u.searchParams.has("fresh"))e.respondWith(page(r));
      return;
    }
    if(VOICE.includes(u.pathname))e.respondWith(keep(MINE,r,u.pathname));
    else if(u.pathname.startsWith(BASE+"real3d/")&&u.pathname.endsWith(".webp"))e.respondWith(keep(R3D,r,u.pathname+u.search));
    return; /* そのほか（ほかのゲーム・アイコン・manifest など）は、今まで通りブラウザに まかせる */
  }
    /* 字の形は、花合わせの画面が読む時だけ しまう（ほかのゲームの分は、そのまま通す） */
  if(u.hostname==="fonts.googleapis.com"||u.hostname==="fonts.gstatic.com")e.respondWith((async()=>{
    const c=e.clientId&&await self.clients.get(e.clientId);
    if(!c||!mine(new URL(c.url)))return fetch(r);
    return u.hostname==="fonts.googleapis.com"?fontCss(r.url):keep(FONT,cors(r.url),r.url);
  })());
});
const mine=u=>u.origin===self.location.origin&&(u.pathname===BASE||u.pathname===PAGE);

self.addEventListener("message",e=>{
  const d=e.data||{},port=e.ports&&e.ports[0];
  if(d.t==="hana-ver"&&port)e.waitUntil((async()=>{
    const c=await caches.open(MINE);port.postMessage({ver:VER,ready:!!(await c.match(PAGE))});
  })());
  /* はじめて開いた時に、もう読み終わっていた字の形とリアル3Dの絵を しまう */
  if(d.t==="hana-keep"&&Array.isArray(d.urls))e.waitUntil((async()=>{
    const f=await caches.open(FONT),g=await caches.open(R3D);
    for(const x of d.urls.slice(0,250)){
      try{
        const u=new URL(x),font=/^https:\/\/fonts\.(googleapis|gstatic)\.com$/.test(u.origin);
        if(!font&&!(u.origin===self.location.origin&&u.pathname.startsWith(BASE+"real3d/")))continue;
        const c=font?f:g,key=font?x:u.pathname+u.search;if(await c.match(key))continue;
        const r=await fetch(new Request(x,{mode:"cors",credentials:"omit",cache:"force-cache"}));if(r.ok)await c.put(key,r);
      }catch(err){}
    }
  })());
});
