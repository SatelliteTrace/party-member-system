import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  base: "/admin/",
  plugins: [react(), tailwindcss()],
  server: {
    port: 5174,
    host: "127.0.0.1",
    proxy: {
      "/api": {
        target: process.env.BACKEND_URL || "http://127.0.0.1:8888",
        changeOrigin: true,
      },
      "/uploads": {
        target: process.env.BACKEND_URL || "http://127.0.0.1:8888",
        changeOrigin: true,
      },
    },
  },
});
