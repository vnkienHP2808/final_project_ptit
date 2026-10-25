import { useState, type ReactNode } from 'react'
import { Tooltip } from 'antd'
import { NavLink, useLocation } from 'react-router-dom'
import {
  CalculatorOutlined,
  DashboardOutlined,
  InboxOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  PercentageOutlined,
  ProfileOutlined,
  ShopOutlined,
  ShoppingCartOutlined,
  TeamOutlined,
  UserOutlined
} from '@ant-design/icons'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import { MENU_ITEMS } from '@/shared/constants/menu.constant'
import { MANAGEMENT_MENU_PATHS } from './management-menu.constant'

interface HomeModule {
  key: string
  title: string
  icon: ReactNode
}

const HOME_MODULES: HomeModule[] = [
  { key: 'dashboard', title: 'Thống kê', icon: <DashboardOutlined /> },
  { key: 'products', title: 'Sản phẩm', icon: <ShopOutlined /> },
  { key: 'pos', title: 'Bán hàng - POS', icon: <ProfileOutlined /> },
  { key: 'purchase-orders', title: 'Đơn mua hàng', icon: <ShoppingCartOutlined /> },
  { key: 'stocktake', title: 'Kiểm kê', icon: <InboxOutlined /> },
  { key: 'employees', title: 'Nhân sự & chấm công', icon: <TeamOutlined /> }
]

const MENU_ICONS: Record<string, ReactNode> = {
  '/tax-categories': <PercentageOutlined />,
  '/salary-rules': <CalculatorOutlined />,
  '/admin/users': <UserOutlined />
}

const SIDEBAR_STORAGE_KEY = 'home-sidebar-collapsed'

const getInitialCollapsed = () => {
  const stored = window.localStorage.getItem(SIDEBAR_STORAGE_KEY)
  if (stored !== null) return stored === '1'
  return window.innerWidth < 1024
}

const AppSidebar = () => {
  const { user } = useAuthenHook()
  const { pathname } = useLocation()
  const [isCollapsed, setIsCollapsed] = useState(getInitialCollapsed)
  const [activeModule, setActiveModule] = useState(HOME_MODULES[0].key)
  const isHome = pathname === '/'

  const managementItems = MENU_ITEMS.filter(
    (item) =>
      MANAGEMENT_MENU_PATHS.includes(item.path) &&
      (!item.roles || item.roles.some((role) => user?.roles.includes(role)))
  )

  const toggleSidebar = () => {
    setIsCollapsed((collapsed) => {
      window.localStorage.setItem(SIDEBAR_STORAGE_KEY, collapsed ? '0' : '1')
      return !collapsed
    })
  }

  return (
    <aside
      className={`flex shrink-0 flex-col border-r border-slate-800 bg-slate-900 text-slate-200 transition-[width] duration-300 ease-in-out ${
        isCollapsed ? 'w-[76px]' : 'w-64'
      }`}
    >
      <nav className='flex flex-1 flex-col gap-1 overflow-y-auto p-2'>
        {managementItems.map((item) => (
          <Tooltip key={item.path} title={isCollapsed ? item.label : undefined} placement='right'>
            <NavLink
              to={item.path}
              className={({ isActive }) =>
                `flex w-full items-center justify-start rounded-lg py-2.5 text-sm font-medium transition-all duration-300 ease-in-out ${
                  isCollapsed ? 'pr-0 pl-[22px]' : 'pr-3 pl-3'
                } ${
                  isActive ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-300 hover:bg-white/10 hover:text-white'
                }`
              }
            >
              <span className='text-base leading-none'>{MENU_ICONS[item.path] ?? <DashboardOutlined />}</span>
              <span
                aria-hidden={isCollapsed}
                className={`overflow-hidden whitespace-nowrap transition-all duration-300 ease-in-out ${
                  isCollapsed ? 'ml-0 max-w-0 opacity-0' : 'ml-3 max-w-[180px] opacity-100'
                }`}
              >
                {item.label}
              </span>
            </NavLink>
          </Tooltip>
        ))}

        {HOME_MODULES.map((module) => {
          const isActive = isHome && module.key === activeModule

          return (
            <Tooltip key={module.key} title={isCollapsed ? module.title : undefined} placement='right'>
              <button
                type='button'
                aria-label={module.title}
                aria-current={isActive ? 'page' : undefined}
                onClick={() => setActiveModule(module.key)}
                className={`flex w-full items-center justify-start rounded-lg py-2.5 text-sm font-medium transition-all duration-300 ease-in-out ${
                  isCollapsed ? 'pr-0 pl-[22px]' : 'pr-3 pl-3'
                } ${isActive ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-300 hover:bg-white/10 hover:text-white'}`}
              >
                <span className='text-base leading-none'>{module.icon}</span>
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
              isCollapsed ? 'pr-0 pl-[22px]' : 'pr-3 pl-3'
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
  )
}

export default AppSidebar
