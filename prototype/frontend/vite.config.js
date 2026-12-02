import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 原型独立运行：端口 5174、后端 8001，与主线（5173/8000）互不干扰
export default defineConfig({
  plugins: [vue()],
  base: './',
  server: {
    host: '127.0.0.1',
    port: 5174,
    strictPort: true,
    proxy: { '/api': 'http://127.0.0.1:8001' }
  }
})
