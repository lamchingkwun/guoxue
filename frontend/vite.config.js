import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';
import { uiLanguage } from './scripts/ui-language.mjs';

const BACKEND = process.env.VITE_API_PROXY_TARGET || 'http://localhost:8788';
const BASE_PATH = process.env.VITE_BASE_PATH || '/';

export default defineConfig({
  base: BASE_PATH,
  plugins: [uiLanguage(), vue()],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined;
          if (/node_modules\/(?:vue|@vue|pinia)\//.test(id)) return 'vue';
          if (id.includes('/echarts/') || id.includes('/zrender/')) return 'echarts';
          if (id.includes('/three/')) return 'three';
          if (id.includes('/gsap/')) return 'gsap';
          if (
            id.includes('/motion-v/') ||
            id.includes('/framer-motion/') ||
            id.includes('/@number-flow/') ||
            id.includes('/@formkit/auto-animate/')
          ) {
            return 'motion';
          }
          if (
            id.includes('/ogl/') ||
            id.includes('/atropos/') ||
            id.includes('/canvas-confetti/') ||
            id.includes('/driver.js/')
          ) {
            return 'vfx';
          }
          if (id.includes('/markdown-it/') || id.includes('/dompurify/')) return 'markdown';
          if (id.includes('/lunar-javascript/')) return 'lunar-engine';
          return undefined;
        },
      },
    },
  },
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': { target: BACKEND, changeOrigin: true },
      '/ws': { target: BACKEND, ws: true, changeOrigin: true },
    },
  },
});
