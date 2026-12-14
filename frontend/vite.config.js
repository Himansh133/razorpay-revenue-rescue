import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Keep Basic authentication on the frontend origin via the Vercel proxy.
  define: process.env.VERCEL ? { "import.meta.env.VITE_API_BASE_URL": JSON.stringify("/api") } : {},
  server: {
    port: 5173,
    proxy: {
      '^/(public|health|dashboard/summary|opportunities|invoices|recovery|webhooks|agent)(/|\\?|$)': 'http://127.0.0.1:8000',
    },
  }
})
