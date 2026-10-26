import { useState } from 'react'
import { Avatar, Dropdown, Flex, Tag } from 'antd'
import { DownOutlined, KeyOutlined, LogoutOutlined, ShopOutlined, UserOutlined } from '@ant-design/icons'
import { NavLink, useNavigate } from 'react-router-dom'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import { MENU_ITEMS } from '@/shared/constants/menu.constant'
import { MANAGEMENT_MENU_PATHS } from '@/app/layout/sidebar/management-menu.constant'
import { ROLE_COLORS, ROLE_LABELS } from '@/shared/constants/role.constant'
import { getErrorMessage } from '@/shared/utils/error.util'
import type { RoleCode } from '@/shared/types/auth.type'
import ChangePasswordModal from './components/change-password-modal'

const Header = () => {
  const { user, logout } = useAuthenHook()
  const navigate = useNavigate()
  const { showSuccess, showError } = useNotificationHook()
  const [isPasswordModalOpen, setPasswordModalOpen] = useState(false)
  const [isAccountMenuOpen, setAccountMenuOpen] = useState(false)

  const handleLogout = async () => {
    try {
      await logout()
      showSuccess('Bạn đã đăng xuất')
    } catch (error) {
      // Đăng xuất thất bại phía backend thì phiên ở máy vẫn bị xoá, vẫn phải cho về trang đăng nhập
      showError(getErrorMessage(error))
    } finally {
      navigate('/login', { replace: true })
    }
  }

  if (!user) return null

  const menuItems = MENU_ITEMS.filter(
    (item) =>
      !MANAGEMENT_MENU_PATHS.includes(item.path) &&
      (!item.roles || item.roles.some((role) => user.roles.includes(role)))
  )

  return (
    <header className='flex items-center justify-between gap-4 border-b border-slate-200 bg-white px-4 py-3 sm:px-6'>
      <Flex align='center' gap={16} className='min-w-0'>
        <Flex align='center' gap={10} className='shrink-0'>
          <Flex align='center' justify='center' className='size-9 rounded-lg bg-blue-600 text-white'>
            <ShopOutlined className='text-lg' />
          </Flex>
          <span className='hidden text-base font-semibold tracking-tight text-slate-800 sm:inline-block'>
            SmallBiz - Hệ thống hỗ trợ quản lý doanh nghiệp
          </span>
        </Flex>

        <nav className='flex items-center gap-1'>
          {menuItems.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              className={({ isActive }) =>
                `rounded-lg px-2 py-1.5 text-[13px] font-medium transition-colors sm:px-3 sm:text-sm ${
                  isActive ? 'bg-blue-50 text-blue-600' : 'text-slate-600 hover:bg-slate-100 hover:text-slate-800'
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </Flex>

      <Dropdown
        menu={{
          items: [
            {
              key: 'change-password',
              icon: <KeyOutlined />,
              label: 'Đổi mật khẩu',
              onClick: () => setPasswordModalOpen(true)
            },
            { type: 'divider' },
            {
              key: 'logout',
              icon: <LogoutOutlined />,
              label: 'Đăng xuất',
              danger: true,
              onClick: handleLogout
            }
          ]
        }}
        placement='bottomRight'
        trigger={['click']}
        open={isAccountMenuOpen}
        onOpenChange={setAccountMenuOpen}
      >
        <button
          type='button'
          aria-label='Mở menu tài khoản'
          className='flex shrink-0 cursor-pointer items-center gap-2 rounded-lg px-2 py-1 transition-colors hover:bg-slate-100'
        >
          <Avatar icon={<UserOutlined />} size={34} className='!bg-blue-600' />
          <Flex vertical align='start' className='hidden leading-tight sm:flex'>
            <span className='max-w-[140px] truncate text-sm font-medium text-slate-800'>{user.fullName}</span>
            <Flex gap={4} className='mt-0.5'>
              {user.roles.map((role: RoleCode) => (
                <Tag key={role} color={ROLE_COLORS[role]} className='!mr-0 text-[11px] leading-4'>
                  {ROLE_LABELS[role]}
                </Tag>
              ))}
            </Flex>
          </Flex>
          <DownOutlined
            className={`text-xs text-slate-400 transition-transform duration-200 ${
              isAccountMenuOpen ? 'rotate-180' : ''
            }`}
          />
        </button>
      </Dropdown>
      <ChangePasswordModal open={isPasswordModalOpen} onClose={() => setPasswordModalOpen(false)} />
    </header>
  )
}
export default Header
