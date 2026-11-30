import { defineConfig } from "@playwright/test";
import { randomUUID } from "node:crypto";
import { tmpdir } from "node:os";
import { join } from "node:path";

const compose = process.env.KHAYAL_TEST_COMPOSE === "1";
const port = Number(process.env.KHAYAL_TEST_PORT || 3039);
const baseURL = compose ? "http://localhost:3000" : "http://127.0.0.1:" + port;

export default defineConfig({
  testDir: "./tests", workers: 1, timeout: 90000, reporter: "list",
  use: {baseURL, channel:process.env.KHAYAL_BROWSER_CHANNEL || undefined,
        timezoneId:"America/Los_Angeles", reducedMotion:"reduce"},
  webServer: compose ? undefined : {
    command:`python -m uvicorn backend.app.main:app --port ${port}`, cwd:"..",
    env:{GEMINI_API_KEY:"", KHAYAL_DB_PATH:join(tmpdir(),"khayal-test-"+randomUUID()+".db")},
    url:baseURL+"/api/health", reuseExistingServer:false,
  },
});
