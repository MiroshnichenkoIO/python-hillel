const CACHE = 'pos-v1'
const START = '/pos/'

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.add(START)))
  self.skipWaiting()
})

self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim())
})

async function fromNetwork(request, key) {
  const response = await fetch(request)
  if (response.ok || response.type === 'opaque') {
    const cache = await caches.open(CACHE)
    await cache.put(key, response.clone())
  }
  return response
}

async function pageOrCache(request) {
  try {
    const response = await fromNetwork(request, START)
    return response.ok ? response : ((await caches.match(START)) ?? response)
  } catch {
    return caches.match(START)
  }
}

async function cacheOrNetwork(request) {
  return (await caches.match(request)) ?? fromNetwork(request, request)
}

self.addEventListener('fetch', (event) => {
  const { request } = event
  const url = new URL(request.url)
  if (request.method !== 'GET' || url.pathname.startsWith('/api/')) return
  if (request.mode === 'navigate') {
    event.respondWith(pageOrCache(request))
  } else {
    event.respondWith(cacheOrNetwork(request))
  }
})
