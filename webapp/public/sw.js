/**
 * OLIGOBOT WebApp Service Worker
 * Uses Workbox for offline caching, background sync, and push notifications
 * Version: 1.0.0
 */

const CACHE_NAME = 'oligobot-v2';
const STATIC_CACHE = 'oligobot-static-v2';
const DYNAMIC_CACHE = 'oligobot-dynamic-v2';
const OFFLINE_CACHE = 'oligobot-offline-v2';

// Assets to cache on install
const STATIC_ASSETS = [
  '/',
  '/index.html',
  '/manifest.json',
  '/css/main.css',
  '/css/themes.css',
  '/css/rtl.css',
  '/js/app.js',
  '/js/auth.js',
  '/js/api.js',
  '/js/chat.js',
  '/js/sidebar.js',
  '/js/components/Message.js',
  '/js/components/ReferencePanel.js',
  '/js/components/ImageUpload.js',
  '/js/components/FileUpload.js',
  '/js/components/StreamingResponse.js',
  '/js/components/EADLPanel.js',
  '/js/stores/chatStore.js',
  '/js/stores/userStore.js',
  '/js/stores/uiStore.js',
  '/js/utils/markdown.js',
  '/js/utils/date.js',
  '/js/utils/helpers.js',
  '/js/i18n/fa.js',
  '/js/i18n/en.js',
  '/offline.html'
];

// Maximum cache sizes
const MAX_OFFLINE_QUEUE = 20;

/**
 * Install event - cache static assets
 */
self.addEventListener('install', (event) => {
  console.log('[SW] Installing...');
  event.waitUntil(
    caches.open(STATIC_CACHE)
      .then((cache) => {
        console.log('[SW] Caching static assets');
        return cache.addAll(STATIC_ASSETS);
      })
      .then(() => self.skipWaiting())
      .catch((err) => console.error('[SW] Install failed:', err))
  );
});

/**
 * Activate event - clean old caches
 */
self.addEventListener('activate', (event) => {
  console.log('[SW] Activating...');
  event.waitUntil(
    caches.keys()
      .then((cacheNames) => {
        return Promise.all(
          cacheNames
            .filter((name) => name !== STATIC_CACHE && name !== DYNAMIC_CACHE && name !== OFFLINE_CACHE)
            .map((name) => {
              console.log('[SW] Deleting old cache:', name);
              return caches.delete(name);
            })
        );
      })
      .then(() => self.clients.claim())
  );
});

/**
 * Fetch event - implement caching strategies
 */
self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);

  // Skip non-GET requests
  if (request.method !== 'GET') {
    // Handle POST for offline queue
    if (request.method === 'POST' && isApiRequest(url)) {
      event.respondWith(handleOfflinePost(request));
    }
    return;
  }

  // Strategy 1: Cache-first for static assets
  if (isStaticAsset(url)) {
    event.respondWith(cacheFirst(request, STATIC_CACHE));
    return;
  }

  // Strategy 2: API requests are never cached — they carry auth tokens and
  // user data. Network only, with an offline fallback.
  if (isApiRequest(url)) {
    event.respondWith(networkOnlyNoStore(request));
    return;
  }

  // Strategy 3: Stale-while-revalidate for other resources
  event.respondWith(staleWhileRevalidate(request, DYNAMIC_CACHE));
});

/**
 * Message event - handle communication from main thread
 */
self.addEventListener('message', (event) => {
  const { type, payload } = event.data || {};

  switch (type) {
    case 'SKIP_WAITING':
      self.skipWaiting();
      break;
    case 'CLEAR_CACHE':
      clearAllCaches().then(() => event.ports[0].postMessage({ success: true }));
      break;
    case 'GET_CACHE_STATUS':
      getCacheStatus().then((status) => event.ports[0].postMessage(status));
      break;
    case 'SYNC_OFFLINE_QUEUE':
      processOfflineQueue().then(() => event.ports[0].postMessage({ success: true }));
      break;
    default:
      console.log('[SW] Unknown message type:', type);
  }
});

/**
 * Sync event - background sync for offline queue
 */
self.addEventListener('sync', (event) => {
  if (event.tag === 'offline-queue-sync') {
    console.log('[SW] Background sync triggered');
    event.waitUntil(processOfflineQueue());
  }
});

/**
 * Push event - handle push notifications
 */
self.addEventListener('push', (event) => {
  if (!event.data) return;

  const data = event.data.json();
  const options = {
    body: data.body || 'New update from OLIGOBOT',
    icon: '/icons/icon-192.png',
    badge: '/icons/icon-72.png',
    vibrate: [200, 100, 200],
    data: data.data || {},
    actions: data.actions || [
      { action: 'open', title: 'باز کردن' },
      { action: 'dismiss', title: 'بستن' }
    ],
    requireInteraction: true,
    dir: 'rtl',
    lang: 'fa'
  };

  event.waitUntil(
    self.registration.showNotification(data.title || 'OLIGOBOT', options)
  );
});

/**
 * Notification click event
 */
self.addEventListener('notificationclick', (event) => {
  event.notification.close();

  if (event.action === 'dismiss') return;

  event.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true })
      .then((clientList) => {
        // Focus existing window if open
        for (const client of clientList) {
          if (client.url.includes(self.location.origin) && 'focus' in client) {
            return client.focus();
          }
        }
        // Open new window
        return clients.openWindow('/');
      })
  );
});

/**
 * Periodic sync event (if supported)
 */
self.addEventListener('periodicsync', (event) => {
  if (event.tag === 'periodic-cache-update') {
    event.waitUntil(updateStaticCache());
  }
});

// ==========================================
// Helper Functions
// ==========================================

function isStaticAsset(url) {
  return url.pathname.match(/\.(css|js|png|jpg|jpeg|svg|ico|woff|woff2|ttf|eot)$/);
}

function isApiRequest(url) {
  return url.pathname.startsWith('/api/');
}

async function cacheFirst(request, cacheName) {
  const cache = await caches.open(cacheName);
  const cached = await cache.match(request);

  if (cached) {
    return cached;
  }

  try {
    const response = await fetch(request);
    if (response.ok) {
      cache.put(request, response.clone());
    }
    return response;
  } catch (err) {
    console.error('[SW] Cache-first fetch failed:', err);
    return new Response('Offline', { status: 503 });
  }
}

async function networkOnlyNoStore(request) {
  try {
    const response = await fetch(request);
    // Explicitly avoid storing API responses in the cache.
    return response;
  } catch (err) {
    return new Response(JSON.stringify({
      error: 'offline',
      message: 'You are offline. Data will sync when connection restores.'
    }), {
      status: 503,
      headers: { 'Content-Type': 'application/json' }
    });
  }
}

async function staleWhileRevalidate(request, cacheName) {
  const cache = await caches.open(cacheName);
  const cached = await cache.match(request);

  const cacheable = !request.headers.get('authorization');
  const fetchPromise = fetch(request)
    .then((response) => {
      if (response.ok && cacheable) {
        cache.put(request, response.clone());
      }
      return response;
    })
    .catch(() => cached);

  return cached || fetchPromise;
}

async function handleOfflinePost(request) {
  try {
    const response = await fetch(request);
    return response;
  } catch (err) {
    // Never persist credentials into the offline queue; a request that needs
    // auth will 401 when replayed later anyway.
    if (request.headers.get('authorization') || request.headers.get('cookie')) {
      return new Response(JSON.stringify({
        error: 'offline',
        message: 'آفلاین هستید؛ پس از اتصال مجدد دوباره تلاش کنید.'
      }), {
        status: 503,
        headers: { 'Content-Type': 'application/json' }
      });
    }
    // Queue for background sync
    await queueOfflineRequest(request);
    return new Response(JSON.stringify({
      queued: true,
      message: 'Request queued for sync when online'
    }), {
      status: 202,
      headers: { 'Content-Type': 'application/json' }
    });
  }
}

async function queueOfflineRequest(request) {
  const cache = await caches.open(OFFLINE_CACHE);
  const queue = await cache.match('offline-queue') || { json: () => Promise.resolve([]) };
  const items = await queue.json();

  if (items.length >= MAX_OFFLINE_QUEUE) {
    items.shift(); // Remove oldest
  }

  const body = await request.clone().text();
  // Defensive: drop any credential-bearing headers before persisting
  const safeHeaders = {};
  for (const [k, v] of request.headers.entries()) {
    if (!['authorization', 'cookie', 'proxy-authorization', 'x-auth-token'].includes(k.toLowerCase())) {
      safeHeaders[k] = v;
    }
  }
  items.push({
    url: request.url,
    method: request.method,
    headers: safeHeaders,
    body,
    timestamp: Date.now()
  });

  const response = new Response(JSON.stringify(items), {
    headers: { 'Content-Type': 'application/json' }
  });
  await cache.put('offline-queue', response);

  // Register background sync
  if ('serviceWorker' in navigator && 'sync' in self.registration) {
    await self.registration.sync.register('offline-queue-sync');
  }
}

async function processOfflineQueue() {
  const cache = await caches.open(OFFLINE_CACHE);
  const queueResponse = await cache.match('offline-queue');
  if (!queueResponse) return;

  const items = await queueResponse.json();
  const remaining = [];

  for (const item of items) {
    try {
      const response = await fetch(item.url, {
        method: item.method,
        headers: item.headers,
        body: item.body
      });
      if (!response.ok) {
        remaining.push(item);
      }
    } catch (err) {
      remaining.push(item);
    }
  }

  const response = new Response(JSON.stringify(remaining), {
    headers: { 'Content-Type': 'application/json' }
  });
  await cache.put('offline-queue', response);

  // Notify main thread
  const clients = await self.clients.matchAll();
  clients.forEach((client) => {
    client.postMessage({ type: 'OFFLINE_QUEUE_SYNCED', remaining: remaining.length });
  });
}

async function clearAllCaches() {
  const cacheNames = await caches.keys();
  await Promise.all(cacheNames.map((name) => caches.delete(name)));
}

async function getCacheStatus() {
  const cacheNames = await caches.keys();
  const status = {};
  for (const name of cacheNames) {
    const cache = await caches.open(name);
    const keys = await cache.keys();
    status[name] = keys.length;
  }
  return status;
}

async function updateStaticCache() {
  const cache = await caches.open(STATIC_CACHE);
  await cache.addAll(STATIC_ASSETS);
}

console.log('[SW] Service Worker loaded');