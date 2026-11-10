import { execSync } from "node:child_process";
import { defineConfig } from "@playwright/test";

// Parallel worktrees run e2e at the same time, so never hard-code the port. E2E_PORT wins when set;
// otherwise ask the OS for a free port once, in the main process. Setting process.env here makes
// Playwright's worker processes (spawned after the config loads) inherit the same value.
if (!process.env.E2E_PORT) {
  process.env.E2E_PORT = execSync(
    `node -e "const s=require('net').createServer();s.listen(0,'127.0.0.1',()=>{process.stdout.write(String(s.address().port));s.close()})"`,
  ).toString().trim();
}
const port = Number(process.env.E2E_PORT);

export default defineConfig({
  testDir: "e2e",
  timeout: 30_000,
  outputDir: "node_modules/.e2e/results", // inside node_modules so it is git-ignored
  reporter: [["list"], ["html", { outputFolder: "node_modules/.e2e/report", open: "never" }]],
  workers: 1, // both projects share one fake service; specs that save settings must not race
  use: { baseURL: `http://127.0.0.1:${port}/app/`, trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { viewport: { width: 1280, height: 860 } } },
    { name: "phone", use: { viewport: { width: 400, height: 860 }, isMobile: true, hasTouch: true } },
  ],
  webServer: {
    command: `uv run --project ../service python ../scripts/run_fake_service.py --port ${port}`,
    cwd: ".", url: `http://127.0.0.1:${port}/health`, reuseExistingServer: false, timeout: 60_000,
  },
});
