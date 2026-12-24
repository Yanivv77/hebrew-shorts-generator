import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

const backend = process.env.BACKEND_URL ?? 'http://localhost:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true,
    proxy: Object.fromEntries(['/api', '/health', '/uploads', '/videos'].map(path => [path, backend])),
  },
  test: { environment: 'jsdom' },
})
