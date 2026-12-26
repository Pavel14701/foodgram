import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      // vite крутится на хосте: локальный dev-стек проброшен на :8000
      // (docker compose -f backend/docker-compose.yml up -d web)
      "/api": "http://localhost:8000",
    },
  },
  test: {
    environment: "jsdom",
    // CSS-модули обрабатываются, имена классов остаются авторскими —
    // это позволяет проверять классы в тестах как в исходниках.
    css: {
      modules: {
        classNameStrategy: "non-scoped",
      },
    },
    setupFiles: ["src/test/setup.ts"],
  },
});
