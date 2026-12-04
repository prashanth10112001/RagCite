import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],

  resolve: {
    alias: {
      "@": fileURLToPath(
        new URL("./src", import.meta.url),
      ),
    },
  },

  test: {
    environment: "node",

    include: [
      "tests/**/*.test.ts",
      "tests/**/*.test.tsx",
    ],

    setupFiles: ["./tests/setup.ts"],

    clearMocks: true,
    restoreMocks: true,

    coverage: {
      provider: "v8",

      include: [
        "src/lib/**/*.ts",
        "src/hooks/**/*.ts",
        "src/components/**/*.tsx",
        "src/app/api/**/*.ts",
      ],

      reporter: ["text", "html", "json-summary"],

      reportsDirectory: "./coverage",

      thresholds: {
  statements: 85,
  branches: 85,
  functions: 70,
  lines: 85,
},
    },
  },
});