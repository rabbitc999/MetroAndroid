import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    watch: { ignored: ["**/backend/target/**", "**/dist/**"] },
    proxy: {
      "/api": "http://127.0.0.1:5174",
      "/localfs": "http://127.0.0.1:5174",
    },
  },
  build: { outDir: "dist" },
});
