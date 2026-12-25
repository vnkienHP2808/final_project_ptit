import { defineConfig, devices } from "@playwright/test";
import { resolve } from "node:path";

const gatewayPort = Number(process.env.AI_UI_E2E_GATEWAY_PORT || 8010);

export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,
  timeout: 30_000,
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    ...devices["Desktop Edge"],
    channel: "msedge",
    baseURL: "http://127.0.0.1:5174",
    viewport: { width: 1440, height: 1000 },
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  webServer: [
    {
      command: `"${resolve(process.platform === "win32" ? "../.venv/Scripts/python.exe" : "../.venv/bin/python")}" -m uvicorn devtools.ui_gateway:app --host 127.0.0.1 --port ${gatewayPort}`,
      cwd: "..",
      url: `http://127.0.0.1:${gatewayPort}/dev-api/config`,
      reuseExistingServer: !process.env.CI,
      env: { AI_TEST_UI_ALLOW_LIVE: "0" },
    },
    {
      command: "npm run dev",
      url: "http://127.0.0.1:5174",
      reuseExistingServer: !process.env.CI,
      env: { AI_TEST_UI_PROXY: `http://127.0.0.1:${gatewayPort}` },
    },
  ],
});
