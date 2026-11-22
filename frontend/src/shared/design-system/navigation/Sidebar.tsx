import { Fragment, type ReactNode } from 'react'
import { Icon } from '../core/Icon'
import type { IconName } from '../core/icon-map'

export type RoleCode = 'ADMIN' | 'OWNER' | 'ACCOUNTANT' | 'SALES_STAFF' | 'WAREHOUSE_STAFF' | 'HR_STAFF'

export interface NavItem {
  key: string
  label: string
  icon?: IconName
  /** Small count pill (records needing attention) */
  count?: number
  /** Roles allowed to see the item; omit = everyone */
  roles?: RoleCode[]
  /** Marks the AI assistant destination (cyan icon) */
  ai?: boolean
}

export interface NavSection {
  title?: string
  items: NavItem[]
}

/** Thuộc tính vỏ app phải gắn lên phần tử của mục menu khi tự render (vd. NavLink) */
export interface NavItemRenderProps {
  className: string
  title?: string
  'aria-current'?: 'page'
  children: ReactNode
}

/** Light navigation rail with grouped, role-filtered destinations; supports both themes. */
export interface SidebarProps {
  sections: NavSection[]
  activeKey?: string
  onNavigate?: (key: string) => void
  /** Current user's role — items whose roles exclude it are hidden */
  role?: RoleCode
  collapsed?: boolean
  onToggleCollapse?: () => void
  /** Path to assets/smallbiz-mark.png relative to the page */
  logoSrc?: string
  productName?: string
  /** Business name under the product name */
  workspaceName?: string
  /** Tự render mục menu (vd. bọc bằng NavLink). Mặc định là <button> gọi onNavigate. Kết quả phải có key = item.key. */
  renderItem?: (item: NavItem, props: NavItemRenderProps) => ReactNode
}

export function Sidebar({
  sections = [],
  activeKey,
  onNavigate,
  role,
  collapsed = false,
  onToggleCollapse,
  logoSrc,
  productName = 'SmallBiz Manager',
  workspaceName,
  renderItem
}: SidebarProps) {
  const visible = (it: NavItem) => !it.roles || !role || it.roles.includes(role)
  return (
    <aside className={'sb-sidebar' + (collapsed ? ' sb-sidebar--collapsed' : '')} aria-label='Điều hướng chính'>
      <div className='sb-sidebar__brand'>
        {logoSrc && <img src={logoSrc} alt='' />}
        <span className='sb-sidebar__brand-name'>
          {productName}
          {workspaceName && <small>{workspaceName}</small>}
        </span>
      </div>
      <nav className='sb-sidebar__nav'>
        {sections.map((sec, si) => {
          const items = (sec.items || []).filter(visible)
          if (!items.length) return null
          return (
            <Fragment key={sec.title || si}>
              {sec.title && <div className='sb-sidebar__group'>{sec.title}</div>}
              {items.map((it) => {
                const active = activeKey === it.key
                const props: NavItemRenderProps = {
                  className: 'sb-navitem' + (active ? ' sb-navitem--active' : '') + (it.ai ? ' sb-navitem--ai' : ''),
                  title: collapsed ? it.label : undefined,
                  'aria-current': active ? 'page' : undefined,
                  children: (
                    <>
                      <span className='sb-navitem__icon'>
                        <Icon name={it.icon || 'appstore'} />
                      </span>
                      <span className='sb-navitem__label'>{it.label}</span>
                      {it.count ? <span className='sb-navitem__count'>{it.count}</span> : null}
                    </>
                  )
                }
                if (renderItem) return renderItem(it, props)
                return (
                  <button
                    key={it.key}
                    type='button'
                    className={props.className}
                    title={props.title}
                    aria-current={props['aria-current']}
                    onClick={() => onNavigate?.(it.key)}
                  >
                    {props.children}
                  </button>
                )
              })}
            </Fragment>
          )
        })}
      </nav>
      {onToggleCollapse && (
        <div className='sb-sidebar__foot'>
          <button
            type='button'
            className='sb-navitem'
            onClick={onToggleCollapse}
            aria-label={collapsed ? 'Mở rộng menu' : 'Thu gọn menu'}
            title={collapsed ? 'Mở rộng menu' : 'Thu gọn menu'}
            aria-expanded={!collapsed}
          >
            <span className='sb-navitem__icon'>
              <Icon name={collapsed ? 'menu-unfold' : 'menu-fold'} />
            </span>
            <span className='sb-navitem__label'>Thu gọn</span>
          </button>
        </div>
      )}
    </aside>
  )
}
