import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: [['html', { open: 'never' }]],
  use: {
    baseURL: 'http://127.0.0.1:4173',
    trace: 'on-first-retry',
  },
  projects: [
    {
      name: 'desktop-chrome',
      use: { ...devices['Desktop Chrome'], channel: 'chrome', viewport: { width: 1440, height: 1000 } },
    },
  ],
  webServer: [{
    command: 'pnpm run preview --host 127.0.0.1',
    port: 4173,
    env: { MAINTENANCE_API_TEST: '1' },
    reuseExistingServer: false,
  }, {
    command: process.platform === 'win32'
      ? '..\\backend\\.venv\\Scripts\\python.exe -m uvicorn maintenance_platform.app:app --app-dir ../backend/src --host 127.0.0.1 --port 8001 --no-access-log'
      : '../backend/.venv/bin/python -m uvicorn maintenance_platform.app:app --app-dir ../backend/src --host 127.0.0.1 --port 8001 --no-access-log',
    port: 8001,
    // Test-only override: do not inherit a developer's persistent catalog path.
    env: { MAINTENANCE_SYNTHETIC_CATALOG_DB: process.env.MAINTENANCE_E2E_CATALOG_DB ?? '' },
    reuseExistingServer: false,
  }],
})
