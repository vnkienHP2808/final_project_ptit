import { useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { Sidebar, Tooltip } from '@/shared/design-system'
import markSrc from '@/shared/design-system/assets/smallbiz-mark.png'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import { buildNavSections, findActiveKey } from '@/app/layout/nav.config'

const SIDEBAR_STORAGE_KEY = 'home-sidebar-collapsed'

const getInitialCollapsed = () => {
  try {
    const stored = window.localStorage.getItem(SIDEBAR_STORAGE_KEY)
    if (stored !== null) return stored === '1'
  } catch {
    // localStorage bị chặn: dùng mặc định theo bề rộng màn hình
  }
  return true
}

const AppSidebar = () => {
  const { user } = useAuthenHook()
  const { pathname } = useLocation()
  const [isCollapsed, setIsCollapsed] = useState(getInitialCollapsed)

  const sections = buildNavSections(user?.roles ?? [])
  const activeKey = findActiveKey(
    pathname,
    sections.flatMap((s) => s.items.map((i) => i.key))
  )

  const toggleSidebar = () => {
    setIsCollapsed((collapsed) => {
      try {
        window.localStorage.setItem(SIDEBAR_STORAGE_KEY, collapsed ? '0' : '1')
      } catch {
        // Không lưu được thì chỉ nhớ trong phiên hiện tại
      }
      return !collapsed
    })
  }

  return (
    <Sidebar
      sections={sections}
      activeKey={activeKey}
      collapsed={isCollapsed}
      onToggleCollapse={toggleSidebar}
      logoSrc={markSrc}
      renderItem={(item, props) => {
        const link = (
          <NavLink
            key={item.key}
            to={item.key}
            end={item.key === '/'}
            className={props.className}
            aria-label={isCollapsed ? item.label : undefined}
            aria-current={props['aria-current']}
          >
            {props.children}
          </NavLink>
        )
        return isCollapsed ? (
          <Tooltip key={item.key} content={item.label} placement='right'>
            {link}
          </Tooltip>
        ) : (
          link
        )
      }}
    />
  )
}

export default AppSidebar
