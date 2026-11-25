// PoultryGuard Service Worker - Web Push & Background Notifications
self.addEventListener('install', function(event) {
  self.skipWaiting();
});

self.addEventListener('activate', function(event) {
  event.waitUntil(self.clients.claim());
});

self.addEventListener('push', function(event) {
  let payload = {
    title: 'PoultryGuard Brooder Alert',
    body: 'Flock status anomaly detected.',
    tag: 'poultryguard-alert',
    icon: '/static/icons/icon-192.png',
    badge: '/static/icons/badge-72.png',
    url: '/',
    vibrate: [300, 150, 300, 150, 600]
  };

  if (event.data) {
    try {
      const data = event.data.json();
      payload = Object.assign(payload, data);
    } catch (e) {
      payload.body = event.data.text();
    }
  }

  const options = {
    body: payload.body,
    icon: payload.icon || '/static/icons/icon-192.png',
    badge: payload.badge || '/static/icons/badge-72.png',
    vibrate: payload.vibrate || [300, 150, 300, 150, 600],
    tag: payload.tag || 'poultryguard-alert',
    renotify: true,
    requireInteraction: true,
    data: {
      url: payload.url || '/'
    },
    actions: [
      { action: 'open', title: 'Open Brooder' },
      { action: 'dismiss', title: 'Dismiss' }
    ]
  };

  event.waitUntil(
    self.registration.showNotification(payload.title, options)
  );
});

self.addEventListener('notificationclick', function(event) {
  event.notification.close();
  if (event.action === 'dismiss') return;

  const targetUrl = (event.notification.data && event.notification.data.url) ? event.notification.data.url : '/';

  event.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true }).then(function(clientList) {
      for (let i = 0; i < clientList.length; i++) {
        const client = clientList[i];
        if (client.url && 'focus' in client) {
          return client.focus();
        }
      }
      if (clients.openWindow) {
        return clients.openWindow(targetUrl);
      }
    })
  );
});
