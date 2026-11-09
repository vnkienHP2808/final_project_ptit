import type { ReactNode } from 'react'
import { Avatar } from '../core/Avatar'
import { Icon } from '../core/Icon'

export interface TopBarProps {
  /** Usually <Breadcrumbs/> */
  title?: ReactNode
  children?: ReactNode
  /** Global search input */
  search?: ReactNode
  /** Icon buttons: notifications, AI panel toggle */
  actions?: ReactNode
  /** name + Vietnamese role label, e.g. { name: 'Trần Thu Hà', role: 'Kế toán' } */
  user?: { name: string; role: string }
  onUserClick?: () => void
  /** Thay nút tài khoản mặc định, vd. bọc nút trong DropdownMenu */
  renderUser?: (button: ReactNode) => ReactNode
}

export function TopBar({ title, children, search, actions, user, onUserClick, renderUser }: TopBarProps) {
  const userButton = user ? (
    <button type='button' className='sb-topbar__user' onClick={onUserClick} aria-label='Mở menu tài khoản'>
      <Avatar name={user.name} size={32} />
      <span>
        <span className='sb-topbar__user-name'>{user.name}</span>
        <span className='sb-topbar__user-role'>{user.role}</span>
      </span>
      <Icon name='down' size={10} style={{ color: 'var(--slate-400)' }} />
    </button>
  ) : null
  return (
    <header className='sb-topbar'>
      <div className='sb-topbar__title'>
        {title}
        {children}
      </div>
      {search && <div className='sb-topbar__search'>{search}</div>}
      <div className='sb-topbar__actions'>
        {actions}
        {user && (
          <>
            <span className='sb-topbar__divider' />
            {renderUser ? renderUser(userButton) : userButton}
          </>
        )}
      </div>
    </header>
  )
}
