import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig(({ mode }) => {
  const desktopPreview = mode === 'desktop-preview'
  return {
    root: desktopPreview ? fileURLToPath(new URL('../desktop/renderer/', import.meta.url)) : undefined,
    publicDir: desktopPreview ? false : undefined,
    plugins: desktopPreview ? [] : [vue()],
    base: mode === 'web' ? '/' : './',
    build: { outDir: mode === 'web' ? 'dist-web' : 'dist' },
    server: { host: '127.0.0.1', port: 5173, strictPort: true, proxy: {
      '/api': { target: 'http://127.0.0.1:8000', ws: true },
    } },
  }
})
