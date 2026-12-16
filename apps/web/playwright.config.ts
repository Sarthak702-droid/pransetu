import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 90000,
  workers: 1,
  use: { baseURL: process.env.PRANA_WEB_URL || "http://localhost:3000", trace:"retain-on-failure", launchOptions: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE ? { executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE, args:["--no-sandbox"] } : {} },
  reporter: [["list"]],
});
