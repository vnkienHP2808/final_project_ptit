/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react-swc'
import fs from 'fs'
import path from 'path'
import tailwindcss from '@tailwindcss/vite'

// Một file .env chung ở gốc repo cho cả dự án (13/11). Máy chưa chuyển vẫn đọc frontend/.env* như cũ.
// Chỉ biến VITE_* được đưa ra trình duyệt, nên các bí mật khác trong .env gốc không lộ ra client.
const rootEnv = path.resolve(__dirname, '..')
const envDir = fs.existsSync(path.join(rootEnv, '.env')) ? rootEnv : __dirname

export default defineConfig({
  plugins: [react(), tailwindcss()],
  envDir,
  server: {
    port: 3000
  },
  css: {
    devSourcemap: true
  },
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src')
    }
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
    css: false
  },
  build: {
    rollupOptions: {
      output: {
      }
    }
  }
})
