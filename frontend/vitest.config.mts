import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: {
    // 让测试也认识 "@/lib/..." 这种路径
    alias: { "@": fileURLToPath(new URL("./", import.meta.url)) },
  },
});
