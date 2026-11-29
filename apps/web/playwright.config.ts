import { defineConfig } from "@playwright/test";

const baseURL = "http://127.0.0.1:3917";
export default defineConfig({
  testDir: "./tests",
  testMatch: "**/*.spec.ts",
  use: {
    baseURL,
    viewport: { width: 390, height: 844 },
    launchOptions: {
      executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
    },
  },
  webServer: {
    command: "pnpm exec next start --hostname 127.0.0.1 --port 3917",
    url: baseURL,
    reuseExistingServer: false,
  },
});
