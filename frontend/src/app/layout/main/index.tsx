import { Outlet } from 'react-router-dom'
import Header from '@/app/layout/header'
import Sidebar from '@/app/layout/sidebar'

// Khung trang cần đăng nhập theo design system: sidebar tối bên trái, thanh trên cùng và vùng nội dung cuộn dọc
const MainLayout = () => {
  return (
    <div className='bg-surface-app flex h-dvh overflow-hidden'>
      <Sidebar />
      <div className='flex min-w-0 flex-1 flex-col'>
        <Header />
        <main className='min-h-0 flex-1 overflow-y-auto p-6'>
          <div className='mx-auto max-w-[var(--layout-content-max)]'>
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}

export default MainLayout
