/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react-swc'
import path from 'path'
import tailwindcss from '@tailwindcss/vite'

// Tách phụ thuộc thành chunk riêng: trình duyệt cache lâu,
// và khi app code đổi cache người dùng không phải tải lại cả thư viện
// Chunk 'react' chỉ gồm lõi React (không phụ thuộc gói nào khác) để không có vòng vendor -> react -> vendor.
// So khớp đúng tên gói: '/react/' trần sẽ bắt nhầm '@floating-ui/react/'.
const REACT_CORE = /\/node_modules\/(react|react-dom|scheduler)\//
const CHART_ONLY =
  /\/node_modules\/(recharts|victory-vendor|d3-[\w-]+|internmap|@reduxjs|react-redux|redux|redux-thunk|immer|reselect|es-toolkit|decimal\.js-light|eventemitter3|tiny-invariant)\//
const manualChunks = (id: string) => {
  if (!id.includes('node_modules')) return undefined
  if (REACT_CORE.test(id)) return 'react'
  // Biểu đồ chỉ dùng ở Trang chủ (lazy): để Rollup tự xếp vào chunk của trang đó thay vì tải ở mọi trang.
  // Gói dùng chung (clsx…) vẫn vào vendor vì Rollup gom phụ thuộc của chunk thủ công vào chính chunk đó.
  if (CHART_ONLY.test(id)) return undefined
  return 'vendor' // react-router, react-hook-form, axios, dayjs, floating-ui và các phụ thuộc còn lại
}

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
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
        manualChunks
      }
    }
  }
})
