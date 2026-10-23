import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react-swc'
import path from 'path'
import tailwindcss from '@tailwindcss/vite'

// Tách phụ thuộc lớn (antd ~ hơn nửa bundle) thành chunk riêng: trình duyệt cache lâu,
// và khi app code đổi cache người dùng không phải tải lại cả thư viện UI
const manualChunks = (id: string) => {
  if (!id.includes('node_modules')) return undefined
  // Tách các gói nền rc-* (modal, select, table...) khỏi antd: mỗi chunk đều dưới 500 kB
  // (antd ~393 kB, rc-* ~182 kB) và trình duyệt cache riêng phần ít thay đổi
  if (id.includes('/rc-') || id.includes('@rc-component')) return 'antd-rc'
  if (id.includes('antd') || id.includes('@ant-design') || id.includes('dayjs')) return 'antd'
  if (id.includes('react-dom') || id.includes('react-router') || id.includes('/react/') || id.includes('/scheduler/') || id.includes('react-hook-form')) {
    return 'react'
  }
  return 'vendor' // axios và các phụ thuộc nhỏ còn lại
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
  build: {
    rollupOptions: {
      output: {
        manualChunks
      }
    }
  }
})
