import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The dev server proxies API + images to the FastAPI process on :8000, so the
// React code can just call fetch("/api/...") with no base URL and no CORS pain.
// A stylesheet link in the head blocks the first paint until it arrives, and on
// a slow phone that is a whole extra round trip before anything shows. The CSS
// is small enough to inline, so it ships inside the HTML instead.
function inlineCss() {
  return {
    name: "inline-css",
    apply: "build",
    enforce: "post",
    transformIndexHtml: {
      order: "post",
      handler(html, ctx) {
        const cssFile = Object.keys(ctx.bundle || {}).find((name) => name.endsWith(".css"));
        if (!cssFile) return html;
        const css = ctx.bundle[cssFile].source;
        delete ctx.bundle[cssFile];
        return html.replace(/<link[^>]*stylesheet[^>]*>/, `<style>${css}</style>`);
      },
    },
  };
}

// The service worker ships from public/ with two placeholders in it:
// __BUILD_HASH__ and __PRECACHE__. This plugin fills both in after the bundle
// is written, because only then are the hashed asset names known.
//
// The hash covers the bundle's file names, the index.html and the worker's own
// source, so any change to the app or to the worker produces a new version.
// Cache names are built from it, which is what makes a deploy land: the new
// worker writes new caches, activates, and deletes every cache that is not
// part of this version.
function serviceWorker() {
  return {
    name: "kitsune-service-worker",
    apply: "build",
    enforce: "post",
    writeBundle(options, bundle) {
      const outDir = options.dir || path.resolve(process.cwd(), "dist");
      const workerPath = path.join(outDir, "service-worker.js");
      if (!fs.existsSync(workerPath)) return;

      const source = fs.readFileSync(workerPath, "utf8");
      const assets = Object.keys(bundle)
        .filter((name) => /\.(js|css)$/.test(name) && fs.existsSync(path.join(outDir, name)))
        .map((name) => `/${name}`);
      const indexHtml = fs.existsSync(path.join(outDir, "index.html"))
        ? fs.readFileSync(path.join(outDir, "index.html"), "utf8")
        : "";

      const hash = crypto
        .createHash("sha256")
        .update(JSON.stringify(Object.keys(bundle).sort()))
        .update(indexHtml)
        .update(source)
        .digest("hex")
        .slice(0, 12);

      const precache = [
        "/",
        "/manifest.webmanifest",
        "/icons/icon-192.png",
        "/icons/icon-512.png",
        "/icons/apple-touch-icon-180.png",
        ...assets,
      ];

      const output = source
        .replaceAll("__BUILD_HASH__", hash)
        .replaceAll("__PRECACHE__", JSON.stringify(precache, null, 2));

      fs.writeFileSync(workerPath, output);
      console.log(`service worker: version ${hash}, ${precache.length} precached entries`);
    },
  };
}

export default defineConfig({
  plugins: [react(), inlineCss(), serviceWorker()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://127.0.0.1:8000", changeOrigin: true },
      // The GraphQL endpoint lives on the API too. In production both are the
      // same origin, so this line only matters for local development.
      "/graphql": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/media": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/ws": { target: "ws://127.0.0.1:8000", ws: true },
    },
  },
});
