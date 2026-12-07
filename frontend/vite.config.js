import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';

const BACKEND = process.env.VITE_API_PROXY_TARGET || 'http://localhost:8788';
const BASE_PATH = process.env.VITE_BASE_PATH || '/';

export default defineConfig({
  base: BASE_PATH,
  plugins: [vue()],
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          echarts: ['echarts'],
          gsap: ['gsap'],
          three: ['three'],
          motion: ['motion-v', '@number-flow/vue', '@formkit/auto-animate'],
          vfx: ['ogl', 'atropos', 'canvas-confetti', 'driver.js'],
        },
      },
    },
  },
  server: {
    host: true,
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': { target: BACKEND, changeOrigin: true },
      '/ws': { target: BACKEND, ws: true, changeOrigin: true },
    },
  },
});
