import { fileURLToPath, URL } from 'node:url';
import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';

const freeMode =
  process.env.FREE_MODE === 'true' ||
  process.env.FREE_MODE === '1' ||
  process.env.VITE_FREE_MODE === 'true' ||
  process.env.VITE_FREE_MODE === '1';

export default defineConfig({
  plugins: [vue()],
  define: {
    __FREE_MODE__: JSON.stringify(freeMode),
  },
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
});
