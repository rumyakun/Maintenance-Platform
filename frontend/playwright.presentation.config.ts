import { defineConfig } from '@playwright/test'
import base from './playwright.config'

export default defineConfig({
  ...base,
  testMatch: 'presentation-flow.pw.ts',
  fullyParallel: false,
  workers: 1,
  reporter: [['list']],
  use: { ...base.use, baseURL: 'http://127.0.0.1:8083' },
  webServer: [{
    command: process.platform === 'win32'
      ? '..\\backend\\.venv\\Scripts\\python.exe ..\\tools\\demo\\present.py --port 8083 --skip-build'
      : '../backend/.venv/bin/python ../tools/demo/present.py --port 8083 --skip-build',
    url: 'http://127.0.0.1:8083/healthz',
    reuseExistingServer: false,
    timeout: 30_000,
  }],
})
