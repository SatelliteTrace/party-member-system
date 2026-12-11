import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import path from 'path';
import {defineConfig} from 'vite';

export default defineConfig(() => {
  return {
    plugins: [react(), tailwindcss()],
    resolve: {
      alias: {
        '@': path.resolve(__dirname, '.'),
      },
    },
    server: {
      hmr: process.env.DISABLE_HMR !== 'true',
      watch: process.env.DISABLE_HMR === 'true' ? null : {},

      // 代理 /api 到 Python 后端（FastAPI）
      // 后端默认运行在 http://127.0.0.1:8888
      // 可用 BACKEND_URL 环境变量覆盖
      proxy: {
        '/admin': {
          target: 'http://127.0.0.1:5174',
          changeOrigin: true,
          ws: true,
        },
        '/api': {
          target: process.env.BACKEND_URL || 'http://127.0.0.1:8888',
          changeOrigin: true,
        },
        '/uploads': {
          target: process.env.BACKEND_URL || 'http://127.0.0.1:8888',
          changeOrigin: true,
        },
      },
    },
  };
});
