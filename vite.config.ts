import { defineConfig } from "vite";
export default defineConfig({
  root: "frontend",
  base: "./",
  publicDir: "../assets/public",
  build: { outDir: "../frontend-dist", emptyOutDir: true, chunkSizeWarningLimit: 1000 },
  server: { host: "127.0.0.1", port: 5177, strictPort: true }
});
