import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    strictPort: true,
    // The browser sees one origin, so the login cookie works without extra setup.
    proxy: { '/api': { target: 'http://127.0.0.1:8000', ws: true } },
  },
})
