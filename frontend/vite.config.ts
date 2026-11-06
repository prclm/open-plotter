import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";

const backend = process.env.KUTTER_BACKEND ?? "http://localhost:8000";

export default defineConfig({
  plugins: [vue()],
  server: {
    proxy: {
      "/api": backend,
      "/ws": { target: backend.replace(/^http/, "ws"), ws: true },
    },
  },
});
