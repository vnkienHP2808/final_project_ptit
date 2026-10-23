import { useState, type ReactNode } from 'react'
import { Alert, Card, Tooltip } from 'antd'
import {
  DashboardOutlined,
  InboxOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  ProfileOutlined,
  ShopOutlined,
  ShoppingCartOutlined,
  TeamOutlined
} from '@ant-design/icons'

interface HomeModule {
  key: string
  title: string
  description: string
  icon: ReactNode
}

const MODULES: HomeModule[] = [
  {
    key: 'dashboard',
    title: 'Thống kê',
    description: 'Doanh thu, tồn kho và dashboard tổng quan',
    icon: <DashboardOutlined />
  },
  {
    key: 'products',
    title: 'Sản phẩm',
    description: 'Quản lý hàng hoá, biến thể và giá bán',
    icon: <ShopOutlined />
  },
  {
    key: 'pos',
    title: 'Bán hàng - POS',
    description: 'Bán hàng tại quầy và xuất hoá đơn',
    icon: <ProfileOutlined />
  },
  {
    key: 'purchase-orders',
    title: 'Đơn mua hàng',
    description: 'Đặt hàng nhà cung cấp và nhập kho',
    icon: <ShoppingCartOutlined />
  },
  {
    key: 'stocktake',
    title: 'Kiểm kê',
    description: 'Chốt số lượng tồn kho theo định kỳ',
    icon: <InboxOutlined />
  },
  {
    key: 'employees',
    title: 'Nhân sự & chấm công',
    description: 'Quản lý nhân viên, chấm công và đơn nghỉ phép',
    icon: <TeamOutlined />
  }
]

const SIDEBAR_STORAGE_KEY = 'home-sidebar-collapsed'

// Mặc định thu gọn trên màn hình nhỏ, ghi nhớ lựa chọn của người dùng ở các lần sau
const getInitialCollapsed = () => {
  const stored = window.localStorage.getItem(SIDEBAR_STORAGE_KEY)
  if (stored !== null) return stored === '1'
  return window.innerWidth < 1024
}

const HomePage = () => {
  const [isCollapsed, setIsCollapsed] = useState(getInitialCollapsed)
  const [activeKey, setActiveKey] = useState(MODULES[0].key)

  const toggleSidebar = () => {
    setIsCollapsed((collapsed) => {
      window.localStorage.setItem(SIDEBAR_STORAGE_KEY, collapsed ? '0' : '1')
      return !collapsed
    })
  }

  return (
    <div className='flex flex-1 overflow-hidden bg-white'>
      {/* Sidebar trái: sát mép màn hình, thu gọn còn icon hoặc mở rộng đầy đủ */}
      <aside
        className={`flex shrink-0 flex-col border-r border-slate-800 bg-slate-900 text-slate-200 transition-[width] duration-300 ease-in-out ${
          isCollapsed ? 'w-[76px]' : 'w-64'
        }`}
      >
        <nav className='flex flex-1 flex-col gap-1 overflow-y-auto p-2'>
          {MODULES.map((module) => {
            const isActive = module.key === activeKey

            return (
              <Tooltip key={module.key} title={isCollapsed ? module.title : undefined} placement='right'>
                <button
                  type='button'
                  aria-label={module.title}
                  aria-current={isActive ? 'page' : undefined}
                  onClick={() => setActiveKey(module.key)}
                  className={`flex w-full items-center justify-start rounded-lg py-2.5 text-sm font-medium transition-all duration-300 ease-in-out ${
                    isCollapsed ? 'pl-[22px] pr-0' : 'pl-3 pr-3'
                  } ${
                    isActive
                      ? 'bg-blue-600 text-white shadow-sm'
                      : 'text-slate-300 hover:bg-white/10 hover:text-white'
                  }`}
                >
                  <span className='text-base leading-none'>{module.icon}</span>
                  {/* Luôn giữ nhãn trong DOM, chỉ co giãn để tránh nhấp nháy khi thu gọn */}
                  <span
                    aria-hidden={isCollapsed}
                    className={`overflow-hidden whitespace-nowrap transition-all duration-300 ease-in-out ${
                      isCollapsed ? 'ml-0 max-w-0 opacity-0' : 'ml-3 max-w-[180px] opacity-100'
                    }`}
                  >
                    {module.title}
                  </span>
                </button>
              </Tooltip>
            )
          })}
        </nav>

        <div className='border-t border-white/10 p-2'>
          <Tooltip title={isCollapsed ? 'Mở rộng menu' : undefined} placement='right'>
            <button
              type='button'
              onClick={toggleSidebar}
              aria-label={isCollapsed ? 'Mở rộng menu' : 'Thu gọn menu'}
              className={`flex w-full items-center justify-start rounded-lg py-2.5 text-sm font-medium text-slate-300 transition-all duration-300 ease-in-out hover:bg-white/10 hover:text-white ${
                isCollapsed ? 'pl-[22px] pr-0' : 'pl-3 pr-3'
              }`}
            >
              {isCollapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
              <span
                aria-hidden={isCollapsed}
                className={`overflow-hidden whitespace-nowrap transition-all duration-300 ease-in-out ${
                  isCollapsed ? 'ml-0 max-w-0 opacity-0' : 'ml-3 max-w-[180px] opacity-100'
                }`}
              >
                Thu gọn
              </span>
            </button>
          </Tooltip>
        </div>
      </aside>

      {/* Nội dung bên phải */}
      <section className='flex-1 overflow-y-auto bg-slate-50 p-4 sm:p-6'>
        <div className='flex flex-col gap-5'>
          <Card className='!shadow-sm'>
            <Alert
              type='info'
              showIcon
              message='Phân hệ đang được hoàn thiện'
              description='Chọn phân hệ khác ở menu bên trái để xem mô tả. Khi hoàn thiện, nội dung sẽ được hiển thị ngay tại đây.'
            />
          </Card>
        </div>
      </section>
    </div>
  )
}

export default HomePage
