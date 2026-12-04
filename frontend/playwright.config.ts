import {
  defineConfig,
  devices,
} from "@playwright/test";

const APP_URL = "http://127.0.0.1:3100";
const BACKEND_URL = "http://127.0.0.1:8101";

export default defineConfig({
  testDir: "./tests/e2e",

  fullyParallel: false,
  workers: 1,

  retries: 0,

  timeout: 60000,

  reporter: [
    ["list"],
    ["html", { open: "never" }],
  ],

  use: {
    baseURL: APP_URL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "retain-on-failure",
  },

  projects: [
    {
      name: "chromium",

      use: {
        ...devices["Desktop Chrome"],
      },
    },
  ],

  webServer: [
    {
      command: "node tests/e2e/mock-backend.mjs",

      url: `${BACKEND_URL}/health`,

      reuseExistingServer: false,

      timeout: 30000,
    },

    {
      command:
        "npm run dev -- --hostname 127.0.0.1 --port 3100",

      url: `${APP_URL}/login`,

      reuseExistingServer: false,

      timeout: 120000,

      env: {
        BACKEND_URL,
        APP_ORIGIN: APP_URL,
        SESSION_COOKIE_SECURE: "false",
        SESSION_MAX_AGE_SECONDS: "3600",
      },
    },
  ],
});