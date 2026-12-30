import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 45000,
  use: {
    baseURL: process.env.NEXORA_URL || "http://127.0.0.1:8017",
    channel: process.platform === "win32" ? "msedge" : undefined,
    viewport: { width: 1360, height: 920 },
  },
});
