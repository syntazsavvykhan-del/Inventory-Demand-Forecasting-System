import { defineConfig } from 'vite';

export default defineConfig({
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: process.env.VITE_DEV_PROXY_TARGET || 'https://inventory-demand-forecasting-system-jtmt.onrender.com',
        changeOrigin: true,
        secure: true,
      },
    },
  },
});
