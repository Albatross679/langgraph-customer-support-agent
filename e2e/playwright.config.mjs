import { defineConfig } from "@playwright/test";

// Runs against the stack from compose.e2e.yaml. PLAYWRIGHT_CHANNEL=chrome uses an installed Chrome.
export default defineConfig({
  testDir: "browser",
  timeout: 120_000,
  workers: 1,
  reporter: "list",
  outputDir: "../.test-tmp/playwright",
  use: {
    baseURL: process.env.E2E_APP_URL ?? "http://127.0.0.1:18080",
    channel: process.env.PLAYWRIGHT_CHANNEL || undefined,
    screenshot: "only-on-failure",
  },
});
