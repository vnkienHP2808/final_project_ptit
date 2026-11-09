import type { ReactNode } from 'react'
import { Icon } from '../core/Icon'
import type { IconName } from '../core/icon-map'
import { Spinner } from '../core/Spinner'

type StateKind = 'empty' | 'no-results' | 'error' | 'permission' | 'loading' | 'offline'

const PRESET: Record<StateKind, { icon: IconName | null; bg: string; fg: string; title: string }> = {
  empty: { icon: 'inbox', bg: 'var(--slate-100)', fg: 'var(--slate-500)', title: 'Chưa có dữ liệu' },
  'no-results': {
    icon: 'file-search',
    bg: 'var(--slate-100)',
    fg: 'var(--slate-500)',
    title: 'Không tìm thấy kết quả phù hợp'
  },
  error: { icon: 'close-circle', bg: 'var(--red-50)', fg: 'var(--red-600)', title: 'Không tải được dữ liệu' },
  permission: { icon: 'lock', bg: 'var(--amber-50)', fg: 'var(--amber-700)', title: 'Không có quyền truy cập' },
  loading: { icon: null, bg: 'var(--blue-50)', fg: 'var(--blue-600)', title: 'Đang tải dữ liệu…' },
  offline: { icon: 'global', bg: 'var(--slate-100)', fg: 'var(--slate-500)', title: 'Mất kết nối' }
}

/** Empty, no-results, error, permission, loading and offline states for pages, tables and panels. */
export interface StateViewProps {
  kind?: StateKind
  title?: ReactNode
  description?: ReactNode
  icon?: IconName
  actions?: ReactNode
  /** Technical reference shown in mono, e.g. error code */
  code?: string
  compact?: boolean
}

export function StateView({
  kind = 'empty',
  title,
  description,
  icon,
  actions,
  code,
  compact = false
}: StateViewProps) {
  const p = PRESET[kind] || PRESET.empty
  const glyph = icon || p.icon
  return (
    <div className={'sb-state' + (compact ? ' sb-state--compact' : '')} role={kind === 'error' ? 'alert' : undefined}>
      <span
        className='sb-state__icon'
        style={{
          background: p.bg,
          color: p.fg,
          width: compact ? 40 : 52,
          height: compact ? 40 : 52,
          fontSize: compact ? 18 : 24
        }}
      >
        {kind === 'loading' ? <Spinner size={compact ? 18 : 22} /> : glyph ? <Icon name={glyph} /> : null}
      </span>
      <h3 className='sb-state__title'>{title || p.title}</h3>
      {description && <p className='sb-state__desc'>{description}</p>}
      {code && <span className='sb-state__code'>{code}</span>}
      {actions && <div className='sb-state__actions'>{actions}</div>}
    </div>
  )
}
