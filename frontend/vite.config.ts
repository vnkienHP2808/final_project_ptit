import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react-swc'
import fs from 'fs'
import path from 'path'
import tailwindcss from '@tailwindcss/vite'

// Tách phụ thuộc lớn (antd ~ hơn nửa bundle) thành chunk riêng: trình duyệt cache lâu,
// và khi app code đổi cache người dùng không phải tải lại cả thư viện UI
const manualChunks = (id: string) => {
  if (!id.includes('node_modules')) return undefined
  // Gộp antd + tất cả rc-*/@rc-component/datejs vào 1 chunk 'antd' để tránh
  // lỗi "Cannot access 'X' before initialization" do import vòng lẫn giữa antd và rc-*
  if (id.includes('/rc-') || id.includes('@rc-component') || id.includes('antd') || id.includes('@ant-design') || id.includes('dayjs')) return 'antd'
  if (id.includes('react-dom') || id.includes('react-router') || id.includes('/react/') || id.includes('/scheduler/') || id.includes('react-hook-form')) {
    return 'react'
  }
  return 'vendor' // axios và các phụ thuộc nhỏ còn lại
}

// Một file .env chung ở gốc repo cho cả dự án (13/11). Máy chưa chuyển vẫn đọc frontend/.env* như cũ.
// Chỉ biến VITE_* được đưa ra trình duyệt, nên các bí mật khác trong .env gốc không lộ ra client.
const rootEnv = path.resolve(__dirname, '..')
const envDir = fs.existsSync(path.join(rootEnv, '.env')) ? rootEnv : __dirname

// https://vitejs.dev/config/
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
  build: {
    rollupOptions: {
      output: {
        manualChunks
      }
    }
  }
})
