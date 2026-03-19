import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/dashboard": {
        target: "http://localhost:8000",
        changeOrigin: true
      },
      "/datasets": {
        target: "http://localhost:8000",
        changeOrigin: true
      },
      "/query": {
        target: "http://localhost:8000",
        changeOrigin: true
      },
      "/upload": {
        target: "http://localhost:8000",
        changeOrigin: true
      },
      "/drilldown": {
        target: "http://localhost:8000",
        changeOrigin: true
      },
      "/health": {
        target: "http://localhost:8000",
        changeOrigin: true
      }
    }
  }
});
