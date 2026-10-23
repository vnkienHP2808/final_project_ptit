import { Outlet, useLocation } from 'react-router-dom'
import Header from '@/app/layout/header'
import Footer from '@/app/layout/footer'

// Khung trang cần đăng nhập: header thông tin người dùng + nội dung từng màn hình + footer
const MainLayout = () => {
  const { pathname } = useLocation()
  // Trang chủ dùng bố cục sidebar sát mép nên không bọc padding của layout
  const isFullBleed = pathname === '/'

  return (
    <div className='flex min-h-dvh flex-col bg-slate-100'>
      <Header />
      <main className={`flex-1 ${isFullBleed ? 'flex flex-col' : 'px-6 py-6'}`}>
        <Outlet />
      </main>
      {/* Trang chủ dùng sidebar chạm đáy nên ẩn footer để không bị lệch khối */}
      {!isFullBleed && <Footer />}
    </div>
  )
}
export default MainLayout
