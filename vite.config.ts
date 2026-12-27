import { defineConfig } from 'vite'
export default defineConfig({ base: './', server: { port: 5199, strictPort: true, watch: { ignored: ['**/data/**'] } }, build: { target: 'esnext', chunkSizeWarningLimit: 4000 } })
