import { Outlet, useLocation } from 'react-router-dom'
import Header from '@/app/layout/header'
import Sidebar from '@/app/layout/sidebar'
import Footer from '@/app/layout/footer'

// Khung trang cần đăng nhập: header thông tin người dùng, sidebar điều hướng và nội dung từng màn hình
const MainLayout = () => {
  const { pathname } = useLocation()
  // Trang chủ giữ nền sáng và ẩn footer để sidebar chạm đáy
  const isHome = pathname === '/'

  return (
    <div className='flex h-dvh flex-col overflow-hidden bg-slate-100'>
      <Header />
      <div className='flex flex-1 overflow-hidden'>
        <Sidebar />
        <div className='flex min-w-0 flex-1 flex-col overflow-hidden'>
          <main className={`flex-1 overflow-y-auto ${isHome ? 'bg-slate-50 p-4 sm:p-6' : 'px-6 py-6'}`}>
            <Outlet />
          </main>
          {!isHome && <Footer />}
        </div>
      </div>
    </div>
  )
}

export default MainLayout
