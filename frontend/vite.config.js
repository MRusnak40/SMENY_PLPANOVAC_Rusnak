import react from '@vitejs/plugin-react'
import process from 'node:process'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'
// Vite propojuje React a Tailwind; vyvojova proxy predava API pozadavky backendu.
// https://vite.dev/config/
export default defineConfig({
  devtools: {
    // odstraneni vlastnosti apply povoli vyvojove nastroje i pri sestaveni aplikace.
    apply: 'serve',
  },
  plugins: [react(), tailwindcss()],
  server: {
    watch: {
      // pripojene slozky dockeru ve windows nemuseji predavat udalosti zmen souboru.
      usePolling: process.env.CHOKIDAR_USEPOLLING === 'true',
      interval: 500,
    },
    proxy: {
      '/logs': {
        target: process.env.API_PROXY_TARGET || 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/api': {
        target: process.env.API_PROXY_TARGET || 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
