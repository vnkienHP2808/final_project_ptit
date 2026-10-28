import { useState, type ReactNode } from 'react'
import { Tooltip } from 'antd'
import { NavLink } from 'react-router-dom'
import {
  ApiOutlined,
  AuditOutlined,
  BankOutlined,
  CalculatorOutlined,
  CalendarOutlined,
  ContactsOutlined,
  DashboardOutlined,
  FileTextOutlined,
  InboxOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  MoneyCollectOutlined,
  PercentageOutlined,
  ShoppingCartOutlined,
  ShoppingOutlined,
  ShopOutlined,
  TeamOutlined,
  UserOutlined
} from '@ant-design/icons'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import { MENU_ITEMS } from '@/shared/constants/menu.constant'
import { MANAGEMENT_MENU_PATHS } from './management-menu.constant'

const MENU_ICONS: Record<string, ReactNode> = {
  '/customers': <ContactsOutlined />,
  '/suppliers': <ShopOutlined />,
  '/products': <ShoppingOutlined />,
  '/invoices': <ShoppingCartOutlined />,
  '/stocktakes': <AuditOutlined />,
  '/bank-transactions': <BankOutlined />,
  '/webhooks/sepay': <ApiOutlined />,
  '/purchase-orders': <InboxOutlined />,
  '/tax-categories': <PercentageOutlined />,
  '/salary-rules': <CalculatorOutlined />,
  '/payrolls': <MoneyCollectOutlined />,
  '/employees': <TeamOutlined />,
  '/attendances': <CalendarOutlined />,
  '/leave-requests': <FileTextOutlined />,
  '/admin/users': <UserOutlined />
}

const SIDEBAR_STORAGE_KEY = 'home-sidebar-collapsed'

const getInitialCollapsed = () => {
  const stored = window.localStorage.getItem(SIDEBAR_STORAGE_KEY)
  if (stored !== null) return stored === '1'
  return window.innerWidth < 1024
}

const itemClassName = (isCollapsed: boolean, isActive: boolean) =>
  `flex w-full items-center justify-start rounded-lg py-2.5 text-sm font-medium transition-all duration-300 ease-in-out ${
    isCollapsed ? 'pr-0 pl-[22px]' : 'pr-3 pl-3'
  } ${isActive ? 'bg-white/10 !text-white' : '!text-slate-300 hover:bg-white/10 hover:!text-white'}`

const labelClassName = (isCollapsed: boolean) =>
  `overflow-hidden whitespace-nowrap transition-all duration-300 ease-in-out ${
    isCollapsed ? 'ml-0 max-w-0 opacity-0' : 'ml-3 max-w-[180px] opacity-100'
  }`

const AppSidebar = () => {
  const { user } = useAuthenHook()
  const [isCollapsed, setIsCollapsed] = useState(getInitialCollapsed)

  const managementItems = MENU_ITEMS.filter(
    (item) =>
      MANAGEMENT_MENU_PATHS.includes(item.path) &&
      (!item.roles || item.roles.some((role) => user?.roles.includes(role)))
  )

  // Tài khoản luôn nằm cuối danh sách; các mục quản lý còn lại xếp ngay phía trên
  const accountItem = managementItems.find((item) => item.path === '/admin/users')
  const otherManagementItems = managementItems.filter((item) => item.path !== '/admin/users')
  const bottomItems = accountItem ? [...otherManagementItems, accountItem] : otherManagementItems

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
        {/* Các mục quản lý, Tài khoản nằm cuối cùng */}
        {bottomItems.map((item) => (
          <Tooltip key={item.path} title={isCollapsed ? item.label : undefined} placement='right'>
            <NavLink to={item.path} className={({ isActive }) => itemClassName(isCollapsed, isActive)}>
              <span className='text-base leading-none'>{MENU_ICONS[item.path] ?? <DashboardOutlined />}</span>
              <span aria-hidden={isCollapsed} className={labelClassName(isCollapsed)}>
                {item.label}
              </span>
            </NavLink>
          </Tooltip>
        ))}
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
