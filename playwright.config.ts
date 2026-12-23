import { defineConfig, devices } from "@playwright/test";

// Browser tests. Two projects, each against its own TEST-ONLY server:
// - "pwa": the PWA (docs/specs/pwa.md, talks.md, news.md and capture.md), against e2e/worker.ts, a Worker that plays Cloudflare Access;
// - "viewer": the local viewer (docs/specs/viewer.md, ADR-0017), against viewer/serve.py on invented items
//   (e2e/start-viewer.py, needs uv).
// PW_CHROME_PATH lets a machine without Playwright's own browser use an installed Chrome.
const launchOptions = process.env.PW_CHROME_PATH ? { executablePath: process.env.PW_CHROME_PATH } : {};

export default defineConfig({
  testDir: "e2e",
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    browserName: "chromium",
    launchOptions,
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "pwa",
      testMatch: ["pwa.spec.ts", "capture.spec.ts"],
      use: { ...devices["Pixel 7"], browserName: "chromium", launchOptions, baseURL: "http://localhost:8788" },
    },
    {
      name: "viewer",
      testMatch: "viewer.spec.ts",
      use: { ...devices["Desktop Chrome"], launchOptions, baseURL: "http://127.0.0.1:8766" },
    },
  ],
  webServer: [
    {
      command: "node e2e/start-server.mjs",
      url: "http://localhost:8788/",
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
    {
      command: "uv run e2e/start-viewer.py",
      url: "http://127.0.0.1:8766/",
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
  ],
});
