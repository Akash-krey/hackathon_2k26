import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { resolve } from 'node:path'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  base: './',
  plugins: [react(), tailwindcss()],
  build: {
    rollupOptions: {
      input: {
        index: resolve(process.cwd(), 'index.html'),
        wind_turbine_simulator: resolve(process.cwd(), 'wind_turbine_simulator.html'),
        reservoir_simulator: resolve(process.cwd(), 'reservoir_simulator.html'),
      },
    },
  },
  server: {
    proxy: {
      '/forecast-wind': 'http://127.0.0.1:8000',
      '/recommendations': 'http://127.0.0.1:8000',
      '/leak-visual': 'http://127.0.0.1:8000',
      '/leak-alerts': 'http://127.0.0.1:8000',
      '/simulation-snapshot': 'http://127.0.0.1:8000',
    },
  },
})
