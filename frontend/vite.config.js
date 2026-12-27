import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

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

export default defineConfig({
  plugins: [react(), inlineCss()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/media": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/ws": { target: "ws://127.0.0.1:8000", ws: true },
    },
  },
});
