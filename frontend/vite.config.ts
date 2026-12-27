import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig(({ mode }) => {
  // tippy в jsdom не работает (cjs-interop без __esModule + геометрия
  // popper): стаб с реестром состояний булбла (src/test/tippy-stub.ts);
  // алиас только в test-mode: прод-бандл собирается с настоящим tippy.
  const tippyAlias =
    mode === "test"
      ? {
          "tippy.js": fileURLToPath(
            new URL("./src/test/tippy-stub.ts", import.meta.url),
          ),
        }
      : {};
  return {
    plugins: [react()],
    resolve: {
      alias: tippyAlias,
    },
    server: {
      proxy: {
        // vite крутится на хосте: локальный dev-стек проброшен на :8000
        // (docker compose -f backend/docker-compose.yml up -d web)
        "/api": "http://localhost:8000",
      },
    },
    test: {
      environment: "jsdom",
      // extension-bubble-menu (и @tiptap/react, который его тянет)
      // инлайнится, чтобы resolve-алиас выше применялся к его
      // import tippy из node_modules (внешние модули Node резолвит сам).
      server: {
        deps: {
          inline: ["@tiptap/react", "@tiptap/extension-bubble-menu"],
        },
      },
      // CSS-модули обрабатываются, имена классов остаются авторскими -
      // это позволяет проверять классы в тестах как в исходниках.
      css: {
        modules: {
          classNameStrategy: "non-scoped",
        },
      },
      setupFiles: ["src/test/setup.ts"],
    },
  };
});
