// 1 in 100 Billion Service Worker (Offline Cache & Instant Loading)
const CACHE_NAME = '100bcards-cache-3a96c692';
const PRECACHE_ASSETS = [
  '/',
  '/index.html',
  '/archive-c2b662dea3f2.woff',
  '/archive-c9fbf57f8067.woff'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(PRECACHE_ASSETS);
    }).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.map((key) => {
          if (key !== CACHE_NAME) {
            return caches.delete(key);
          }
        })
      );
    }).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);
  // 只拦截同源的 GET 请求
  if (event.request.method !== 'GET' || url.origin !== location.origin) {
    return;
  }

  // 针对静态资源和主页采用 Stale-While-Revalidate 策略：
  // 优先本地秒级返回缓存，同时后台静默拉取最新版更新本地缓存
  event.respondWith(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.match(event.request).then((cachedResponse) => {
        const fetchPromise = fetch(event.request).then((networkResponse) => {
          if (networkResponse && networkResponse.status === 200) {
            cache.put(event.request, networkResponse.clone());
          }
          return networkResponse;
        }).catch(() => cachedResponse);

        return cachedResponse || fetchPromise;
      });
    })
  );
});
