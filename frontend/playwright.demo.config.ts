import { defineConfig } from '@playwright/test'
import base from './playwright.config'

export default defineConfig({
  ...base,
  metadata: { demo: true },
  testMatch: ['report-flow.spec.ts', 'report-search.spec.ts'],
  fullyParallel: false,
  workers: 1,
  reporter: [['list']],
  use: { ...base.use, baseURL: 'http://127.0.0.1:8081' },
  webServer: [{
    command: process.platform === 'win32'
      ? '..\\backend\\.venv\\Scripts\\python.exe ..\\tools\\demo\\serve.py --port 8081 --skip-build'
      : '../backend/.venv/bin/python ../tools/demo/serve.py --port 8081 --skip-build',
    url: 'http://127.0.0.1:8081/healthz',
    reuseExistingServer: false,
    timeout: 30_000,
  }],
})
