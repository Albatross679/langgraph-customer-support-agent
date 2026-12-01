import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      // The Compose stack's nginx listens on 8000 and forwards /api/ to FastAPI.
      "/api": {
        target: process.env.API_PROXY_TARGET ?? "http://localhost:8000",
      },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: "./src/test/setup.ts",
    css: true,
  },
});
