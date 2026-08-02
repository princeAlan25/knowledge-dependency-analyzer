import { fileURLToPath, URL } from "node:url";

import react from "@vitejs/plugin-react";
// From vitest rather than vite, so the `test` block below is typed rather than tolerated.
import { defineConfig } from "vitest/config";

const resolvePath = (path: string) => fileURLToPath(new URL(path, import.meta.url));

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@app": resolvePath("./src/app"),
      "@pages": resolvePath("./src/pages"),
      "@features": resolvePath("./src/features"),
      "@entities": resolvePath("./src/entities"),
      "@shared": resolvePath("./src/shared"),
    },
  },
  server: {
    // The API runs as a separate process. Proxying rather than pointing the client at
    // http://localhost:8000 keeps the browser on one origin, so there is no CORS
    // configuration to get wrong in development and none to forget in production.
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
  test: {
    globals: true,
    environment: "jsdom",
    setupFiles: ["./src/shared/test/setup.ts"],
    css: false,
  },
});
