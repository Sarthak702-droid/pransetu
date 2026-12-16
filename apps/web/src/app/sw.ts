/// <reference lib="webworker" />
import { defaultCache } from "@serwist/next/worker";
import type { PrecacheEntry, SerwistGlobalConfig } from "serwist";
import { NetworkOnly, CacheFirst, ExpirationPlugin, Serwist } from "serwist";

declare global {
  interface WorkerGlobalScope extends SerwistGlobalConfig {
    __SW_MANIFEST: (PrecacheEntry | string)[] | undefined;
  }
}

declare const self: ServiceWorkerGlobalScope;

const serwist = new Serwist({
  precacheEntries: self.__SW_MANIFEST,
  skipWaiting: true,
  clientsClaim: true,
  navigationPreload: true,
  runtimeCaching: [
    { matcher: ({url}) => url.pathname.startsWith("/api/"), handler: new NetworkOnly() },
    { matcher: ({url}) => url.hostname === "tile.openstreetmap.org", handler: new CacheFirst({cacheName:"prana-viewed-map-tiles", plugins:[new ExpirationPlugin({maxEntries:300,maxAgeSeconds:86400})]}) },
    ...defaultCache,
  ],
});

serwist.addEventListeners();
