import path from "node:path";

import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "."),
      // The real package throws outside a server component; tests import the
      // client directly, so the marker is stubbed.
      "server-only": path.resolve(__dirname, "tests/stubs/server-only.ts"),
    },
  },
  test: {
    environment: "node",
    env: { API_MODE: "fixtures" },
    include: ["tests/**/*.test.{ts,tsx}"],
  },
});
