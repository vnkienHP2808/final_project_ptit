import type { ReactNode } from 'react'
import { IconButton } from '../core/IconButton'
import { useLayer } from '../internal/useLayer'

export interface SidePanelProps {
  open?: boolean
  /** Small label above title, e.g. "Nguồn trích dẫn" or "Giao dịch #BT-2041" */
  eyebrow?: ReactNode
  title: ReactNode
  actions?: ReactNode
  footer?: ReactNode
  onClose?: () => void
  width?: number | string
  /** Render in normal flow (inside a flex layout) instead of fixed to the viewport */
  inline?: boolean
  /** Dim the page behind */
  overlay?: boolean
  children?: ReactNode
}

export function SidePanel({
  open = true,
  eyebrow,
  title,
  actions,
  footer,
  onClose,
  width,
  inline = false,
  overlay = false,
  children
}: SidePanelProps) {
  // Panel phủ lên trang thì Esc đóng được như dialog; panel nằm trong layout thì không chiếm phím Esc
  useLayer(open && overlay, onClose)
  if (!open) return null
  const panel = (
    <aside
      className={'sb-sidepanel' + (inline ? ' sb-sidepanel--inline' : '')}
      style={{ width, zIndex: overlay ? 'var(--z-dialog)' : undefined }}
      role='dialog'
      aria-label={typeof title === 'string' ? title : undefined}
    >
      <div className='sb-sidepanel__head'>
        <div style={{ flex: 1, minWidth: 0 }}>
          {eyebrow && <div className='sb-sidepanel__eyebrow'>{eyebrow}</div>}
          <h2 className='sb-sidepanel__title'>{title}</h2>
        </div>
        {actions}
        {onClose && <IconButton icon='close' label='Đóng' size='sm' tooltip={false} onClick={onClose} />}
      </div>
      <div className='sb-sidepanel__body'>{children}</div>
      {footer && <div className='sb-sidepanel__foot'>{footer}</div>}
    </aside>
  )
  if (!overlay) return panel
  return (
    <>
      <div className='sb-overlay' style={{ background: 'rgba(15,23,42,.25)' }} onClick={onClose} />
      {panel}
    </>
  )
}
