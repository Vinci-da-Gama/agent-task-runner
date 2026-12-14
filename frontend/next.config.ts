import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { NextConfig } from "next";

// 所有环境变量（含密钥）只放在仓库根目录的 .env。
// 前端只需要里面两个非机密变量：NEXT_PUBLIC_WS_URL、API_URL。
// 机密（ANTHROPIC_API_KEY、SUPABASE_SECRET_KEY）绝对不能进前端。
function readRootEnv(): Record<string, string> {
  try {
    const text = readFileSync(resolve(process.cwd(), "..", ".env"), "utf8");
    const env: Record<string, string> = {};
    for (const line of text.split("\n")) {
      const trimmed = line.trim();
      if (!trimmed || trimmed.startsWith("#")) continue;
      const eq = trimmed.indexOf("=");
      if (eq === -1) continue;
      env[trimmed.slice(0, eq).trim()] = trimmed.slice(eq + 1).trim();
    }
    return env;
  } catch {
    return {}; // 没有 .env（比如 CI）时用默认值
  }
}

const rootEnv = readRootEnv();
const wsUrl =
  process.env.NEXT_PUBLIC_WS_URL || rootEnv.NEXT_PUBLIC_WS_URL || "ws://localhost:8000/ws";

// API_URL 只给服务端用（/history 页），不放进 nextConfig.env，避免被内联进浏览器代码
const apiUrl = process.env.API_URL || rootEnv.API_URL;
if (apiUrl) process.env.API_URL = apiUrl;

const nextConfig: NextConfig = {
  /* config options here */
  cacheComponents: true,
  partialPrefetching: true,
  env: {
    // 这个会内联进浏览器代码，所以只能放非机密的公开变量
    NEXT_PUBLIC_WS_URL: wsUrl,
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
