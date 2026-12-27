import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The dev server proxies API + images to the FastAPI process on :8000, so the
// React code can just call fetch("/api/...") with no base URL and no CORS pain.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/media": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/ws": { target: "ws://127.0.0.1:8000", ws: true },
    },
  },
});
