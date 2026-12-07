import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 生产构建挂到门户同一源下的 /agent-security/（由门户 nginx 反向代理到本机 8090），
// 开发环境仍在根路径，保持 vite proxy 不变。
const PROD_BASE = '/agent-security/'

export default defineConfig(({ command }) => ({
  base: command === 'build' ? PROD_BASE : '/',
  plugins: [vue()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
  build: {
    chunkSizeWarningLimit: 1200,
    rollupOptions: {
      output: {
        manualChunks: {
          'vendor-vue': ['vue', 'vue-router'],
          'vendor-element': ['element-plus', '@element-plus/icons-vue'],
          'vendor-echarts': ['echarts'],
        },
      },
    },
  },
}))
