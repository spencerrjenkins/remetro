import { defineConfig } from "vite";

// base is relative so the built site works on GitHub Pages project sites and any sub-path
export default defineConfig({
  base: "./",
  build: { target: "es2022", sourcemap: true, chunkSizeWarningLimit: 1200 },
  // 511.org (Caltrain, Muni, VTA, SMART) sends no CORS header, so its feeds work only behind a
  // server: this one, during development.  The visitor's own key is in the forwarded query.
  server: { proxy: { "/proxy-511": { target: "https://api.511.org", changeOrigin: true, rewrite: (p) => p.replace(/^\/proxy-511/, "") } } },
});
