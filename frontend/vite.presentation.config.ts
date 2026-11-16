import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  build: {
    outDir: 'presentation/dist',
    rollupOptions: { input: fileURLToPath(new URL('./presentation.html', import.meta.url)) },
  },
})
