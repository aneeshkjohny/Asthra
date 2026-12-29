import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8787',
        changeOrigin: false, // keep Host = Origin for the backend's same-origin check
      },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
  test: { css: true }, // a test checks the colours in styles.css
})
