import { useState, type ReactElement } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { Breadcrumbs, Button, DropdownMenu, TopBar } from '@/shared/design-system'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import useThemeMode, { DARK_MODE_ENABLED } from '@/shared/hook/useThemeMode'
import { ROLE_LABELS } from '@/shared/constants/role.constant'
import { getErrorMessage } from '@/shared/utils/error.util'
import { findNavLabel } from '@/app/layout/nav.config'
import { useAssistantPanel } from '@/app/layout/assistant-panel/assistant-panel.context'
import ChangePasswordModal from './components/change-password-modal'

const Header = () => {
  const { user, logout } = useAuthenHook()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const { showSuccess, showError } = useNotificationHook()
  const { mode, toggle } = useThemeMode()
  const [isPasswordModalOpen, setPasswordModalOpen] = useState(false)
  const assistantPanel = useAssistantPanel()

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

  const pageLabel = pathname === '/' ? undefined : findNavLabel(pathname)
  const crumbs = pageLabel
    ? [{ label: 'Trang chủ', onClick: () => navigate('/') }, { label: pageLabel }]
    : [{ label: 'Trang chủ' }]

  return (
    <>
      <TopBar
        title={<Breadcrumbs items={crumbs} />}
        actions={
          // Mọi vai trò đều dùng được trợ lý; ở trang Trợ lý thì không cần panel
          assistantPanel && pathname !== '/assistant' ? (
            <Button
              variant={assistantPanel.open ? 'subtle' : 'ai'}
              size='sm'
              icon='robot'
              aria-expanded={assistantPanel.open}
              onClick={assistantPanel.toggle}
            >
              Hỏi trợ lý
            </Button>
          ) : undefined
        }
        user={{ name: user.fullName, role: user.roles.map((r) => ROLE_LABELS[r]).join(', ') }}
        renderUser={(button) => (
          <DropdownMenu
            trigger={button as ReactElement}
            items={[
              {
                key: 'change-password',
                label: 'Đổi mật khẩu',
                icon: 'key',
                onSelect: () => setPasswordModalOpen(true)
              },
              // Mục đổi giao diện chỉ hiện khi giao diện tối được bật cho toàn app
              ...(DARK_MODE_ENABLED
                ? [
                    {
                      key: 'theme',
                      label: mode === 'dark' ? 'Giao diện sáng' : 'Giao diện tối',
                      icon: 'bulb' as const,
                      onSelect: toggle
                    }
                  ]
                : []),
              { key: 'divider', type: 'divider' },
              { key: 'logout', label: 'Đăng xuất', icon: 'logout', danger: true, onSelect: handleLogout }
            ]}
          />
        )}
      />
      <ChangePasswordModal open={isPasswordModalOpen} onClose={() => setPasswordModalOpen(false)} />
    </>
  )
}
export default Header
