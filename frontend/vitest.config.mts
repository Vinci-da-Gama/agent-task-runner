import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: {
    // so tests understand "@/" path aliases too
    alias: { "@": fileURLToPath(new URL("./", import.meta.url)) },
  },
});
