import { defineConfig } from '@playwright/test'
import base from './playwright.config'

export default defineConfig({
  ...base,
  testMatch: 'interpretation-flow.spec.ts',
  workers: 1,
  retries: 0,
  reporter: [['list']],
  outputDir: './test-results/phase84-ui',
  use: { ...base.use, trace: 'off', screenshot: 'off', video: 'off' },
  webServer: [{
    command: 'pnpm run preview --host 127.0.0.1', port: 4173, reuseExistingServer: false,
    env: { MAINTENANCE_API_TEST: '1' },
  }, {
    command: process.platform === 'win32'
      ? '..\\backend\\.venv\\Scripts\\python.exe -m uvicorn phase84_ui_server:app --app-dir ../backend/tests --host 127.0.0.1 --port 8001 --no-access-log'
      : '../backend/.venv/bin/python -m uvicorn phase84_ui_server:app --app-dir ../backend/tests --host 127.0.0.1 --port 8001 --no-access-log',
    port: 8001, reuseExistingServer: false, env: { MAINTENANCE_SYNTHETIC_CATALOG_DB: '' },
  }],
})
