import { Outlet } from 'react-router-dom'
import Header from '@/app/layout/header'
import Footer from '@/app/layout/footer'

// Khung tran cần đăng nhập: header thông tin người dùng + nội dung từng màn hình + footer
const MainLayout = () => {
  return (
    <div className='flex min-h-dvh flex-col bg-slate-100'>
      <Header />
      <main className='flex-1 px-6 py-6'>
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}
export default MainLayout
