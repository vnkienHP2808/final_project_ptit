import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5174,
    strictPort: true,
    proxy: {
      "/dev-api": {
        target: process.env.AI_TEST_UI_PROXY || "http://127.0.0.1:8010",
        changeOrigin: true,
      },
    },
  },
});
