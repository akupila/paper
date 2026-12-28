import { defineConfig } from 'vite'
/** For scripts/publish_preview.sh: the page alone, as the cities are there already. */
export default defineConfig({ publicDir: false, build: { target: 'esnext', chunkSizeWarningLimit: 4000 } })
