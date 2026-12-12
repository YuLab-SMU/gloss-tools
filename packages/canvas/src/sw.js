/* Offline-First PWA Service Worker for Gloss Zero-Upload Web App.
 * Caches versioned static assets and lazy chunks locally; NEVER intercepts `/api/*` localhost calls.
 */
"use strict";

var CACHE_NAME = "gloss-webapp-v1";

self.addEventListener("install", function (ev) {
  self.skipWaiting();
  ev.waitUntil(
    caches.open(CACHE_NAME).then(function (cache) {
      return cache.addAll(["./", "./index.html"]).catch(function () {});
    })
  );
});

self.addEventListener("activate", function (ev) {
  ev.waitUntil(
    caches.keys().then(function (names) {
      return Promise.all(
        names.filter(function (n) { return n !== CACHE_NAME; }).map(function (n) { return caches.delete(n); })
      );
    }).then(function () { return self.clients.claim(); })
  );
});

self.addEventListener("fetch", function (ev) {
  var req = ev.request;
  if (req.method !== "GET") return;
  var url = new URL(req.url);
  // Never intercept local engine API or SSE endpoints or cross-origin requests
  if (url.origin !== self.location.origin || url.pathname.indexOf("/api/") >= 0) return;

  // Cache-first for immutable hashed assets & lazy chunks
  if (url.pathname.indexOf("/assets/") >= 0) {
    ev.respondWith(
      caches.match(req).then(function (cached) {
        if (cached) return cached;
        return fetch(req).then(function (resp) {
          if (resp && resp.ok) {
            var clone = resp.clone();
            caches.open(CACHE_NAME).then(function (c) { c.put(req, clone); });
          }
          return resp;
        });
      })
    );
    return;
  }

  // Network-first with offline cache fallback for HTML shell
  ev.respondWith(
    fetch(req).then(function (resp) {
      if (resp && resp.ok) {
        var clone = resp.clone();
        caches.open(CACHE_NAME).then(function (c) { c.put(req, clone); });
      }
      return resp;
    }).catch(function () {
      return caches.match(req).then(function (hit) { return hit || caches.match("./index.html"); });
    })
  );
});
