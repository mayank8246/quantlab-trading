import { defineConfig } from "@playwright/test";

// Uses the machine's installed Chrome (no browser download). Starts the API + Next unless already running.
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  workers: 1,
  expect: { timeout: 15_000 },
  use: { baseURL: "http://localhost:3000", channel: "chrome", trace: "retain-on-failure" },
  webServer: [
    {
      command: `"../backend/.venv/Scripts/python.exe" -c "import os;os.chdir('../backend');import uvicorn;uvicorn.run('app.main:app',port=8001)"`,
      url: "http://127.0.0.1:8001/api/health", reuseExistingServer: true, timeout: 60_000,
      env: { QL_RATE_LIMIT_ENABLED: "false", QL_BCRYPT_ROUNDS: "4", QL_ADMIN_EMAILS: "admin-e2e@example.com" },
    },
    { command: "npm run dev -- --port 3000", url: "http://localhost:3000/login", reuseExistingServer: true, timeout: 120_000 },
  ],
});
