import { defineConfig, devices } from "@playwright/test";

const baseURL = "http://127.0.0.1:3917";
export default defineConfig({
  testDir: "./tests",
  testMatch: "**/*.spec.ts",
  use: {
    baseURL,
    viewport: { width: 390, height: 844 },
  },
  projects: [
    {
      name: "Chromium",
      use: {
        browserName: "chromium",
        launchOptions: {
          executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
        },
      },
    },
    {
      name: "Mobile WebKit",
      testMatch: ["**/wellness-prototype.spec.ts", "**/expense-*.spec.ts", "**/clinical-retention.spec.ts", "**/clinical-transfer.spec.ts"],
      use: { ...devices["iPhone 13"], browserName: "webkit" },
    },
  ],
  webServer: {
    command: "pnpm exec next start --hostname 127.0.0.1 --port 3917",
    url: baseURL,
    reuseExistingServer: false,
  },
});
