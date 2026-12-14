import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { NextConfig } from "next";

// Every environment variable (including keys) lives only in the .env at the repo root.
// The frontend needs just two non-secret values from it: NEXT_PUBLIC_WS_URL and API_URL.
// Secrets (ANTHROPIC_API_KEY, SUPABASE_SECRET_KEY) must never reach the frontend.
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
    return {}; // no .env (e.g. in CI): fall back to defaults
  }
}

const rootEnv = readRootEnv();
const wsUrl =
  process.env.NEXT_PUBLIC_WS_URL || rootEnv.NEXT_PUBLIC_WS_URL || "ws://localhost:8000/ws";

// API_URL is server-only (the /history page); keep it out of nextConfig.env so it is not inlined into the browser bundle
const apiUrl = process.env.API_URL || rootEnv.API_URL;
if (apiUrl) process.env.API_URL = apiUrl;

const nextConfig: NextConfig = {
  /* config options here */
  cacheComponents: true,
  partialPrefetching: true,
  env: {
    // this gets inlined into the browser bundle, so only non-secret public values belong here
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
