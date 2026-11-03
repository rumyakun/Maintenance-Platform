import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'

const apiTarget = process.env.MAINTENANCE_API_TEST === '1'
  ? 'http://127.0.0.1:8001' : 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  build: { rollupOptions: { input: { main: fileURLToPath(new URL('./index.html', import.meta.url)), legacy: fileURLToPath(new URL('./legacy.html', import.meta.url)) } } },
  server: {
    host: '127.0.0.1',
    proxy: { '/api': { target: apiTarget } },
  },
  preview: {
    host: '127.0.0.1',
    proxy: { '/api': { target: apiTarget } },
  },
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.ts',
    include: ['src/**/*.test.{ts,tsx}'],
    css: true,
  },
})
