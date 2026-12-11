import { defineConfig } from "vite";

// base is relative so the built site works on GitHub Pages project sites and any sub-path
export default defineConfig({
  base: "./",
  build: { target: "es2022", sourcemap: true, chunkSizeWarningLimit: 1200 },
});
