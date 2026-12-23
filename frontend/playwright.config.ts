import { defineConfig } from "@playwright/test";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const dataDir = mkdtempSync(join(tmpdir(), "teacher-foundation-e2e-"));

export default defineConfig({
  testDir: "./tests",
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:18780",
    headless: true,
    viewport: { width: 1440, height: 1000 },
  },
  webServer: {
    command: `"${resolve("../.venv/Scripts/python.exe")}" "${resolve("../backend/start.py")}" --mode development --port 18780`,
    url: "http://127.0.0.1:18780/api/health/",
    env: { TA_DATA_DIR: dataDir },
    reuseExistingServer: false,
    timeout: 30000,
  },
});
