import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// En desarrollo, las llamadas a /api las reenvío a la API de Python. Así el
// navegador habla siempre con el mismo origen y no hay líos de CORS.
//
// El script "dev" arranca Vite con --max-http-header-size porque las cookies de
// localhost se comparten entre puertos y con las de otras apps Node se pasaba
// de los 16 KB que acepta por defecto, la página daba 431 y ni cargaba
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: process.env.API_URL ?? 'http://localhost:8000',
        changeOrigin: true,
        rewrite: (ruta) => ruta.replace(/^\/api/, ''),
      },
    },
  },
})
