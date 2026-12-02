const cacheName='study-reader-v1'
self.addEventListener('install',e=>e.waitUntil(caches.open(cacheName).then(c=>c.addAll(['/offline.html','/offline-edit.js','/notebook-vault.js'])).then(()=>self.skipWaiting())))
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()))
self.addEventListener('fetch',e=>{
  const path=new URL(e.request.url)
  if(e.request.method!=='GET'||path.origin!==location.origin)return
  if(['/offline.html','/offline-edit.js','/notebook-vault.js'].includes(path.pathname)){
    e.respondWith(caches.open(cacheName).then(async c=>(await c.match(path.pathname))||fetch(e.request)))
  }else if(e.request.mode==='navigate' && path.pathname==='/study'){
    e.respondWith(fetch(e.request).catch(()=>caches.match('/offline.html')))
  }
})
