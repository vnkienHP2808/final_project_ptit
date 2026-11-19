import { useRef, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { Icon } from '../core/Icon'
import { IconButton } from '../core/IconButton'
import type { IconName } from '../core/icon-map'
import { useDialogFocus } from '../internal/useDialogFocus'
import { useLayer } from '../internal/useLayer'

export interface DialogProps {
  open?: boolean
  title: ReactNode
  description?: ReactNode
  icon?: IconName
  /** Colours the icon tile; use 'danger' for delete/cancel confirmations */
  tone?: 'info' | 'warning' | 'danger'
  /** sm 420 · md 560 · lg 760 · xl 1120 (POS, form nhiều cột) */
  size?: 'sm' | 'md' | 'lg' | 'xl'
  /** Buttons, right-aligned: secondary "Hủy" then the primary action */
  footer?: ReactNode
  onClose?: () => void
  /** Position inside nearest relative parent instead of the viewport (previews) */
  inline?: boolean
  /** false: bấm vùng tối không đóng (form nhập nhiều, tránh mất dữ liệu vì bấm nhầm); Esc và nút đóng vẫn đóng */
  closeOnBackdrop?: boolean
  children?: ReactNode
}

export function Dialog({
  open = true,
  title,
  description,
  icon,
  tone,
  size = 'md',
  footer,
  onClose,
  inline = false,
  closeOnBackdrop = true,
  children
}: DialogProps) {
  // Esc đóng dialog chỉ khi không có lớp nổi nào (menu, popover, dialog khác) nằm trên nó
  const { wasTopAtPointerDown } = useLayer(open, onClose)
  const panelRef = useRef<HTMLDivElement>(null)
  const onPanelKeyDown = useDialogFocus(open, panelRef)
  if (!open) return null
  const toneBg = tone === 'danger' ? 'var(--red-50)' : tone === 'warning' ? 'var(--amber-50)' : 'var(--blue-50)'
  const toneFg = tone === 'danger' ? 'var(--red-600)' : tone === 'warning' ? 'var(--amber-600)' : 'var(--blue-600)'
  const node = (
    <div
      className={'sb-overlay' + (inline ? ' sb-overlay--inline' : '')}
      // Ngang lớp SidePanel phủ (--z-dialog): hộp thoại mở từ bảng phụ (duyệt, xác nhận) phải nằm trên bảng đó.
      // Dialog gắn cuối body nên cùng z-index vẫn đứng trên bảng phụ nằm trong #root.
      style={inline ? undefined : { zIndex: 'var(--z-dialog)' }}
      // Bấm vùng tối để đóng, trừ khi lúc nhấn chuột đang có lớp khác (menu, lịch) nằm trên: khi đó chỉ lớp đó đóng
      onMouseDown={(e) => closeOnBackdrop && e.target === e.currentTarget && wasTopAtPointerDown() && onClose?.()}
    >
      <div
        className={['sb-dialog', size !== 'md' && 'sb-dialog--' + size].filter(Boolean).join(' ')}
        ref={panelRef}
        tabIndex={-1}
        onKeyDown={onPanelKeyDown}
        role='dialog'
        aria-modal='true'
        aria-label={typeof title === 'string' ? title : undefined}
      >
        <div className='sb-dialog__head'>
          {icon && (
            <span className='sb-dialog__icon' style={{ background: toneBg, color: toneFg }}>
              <Icon name={icon} />
            </span>
          )}
          <div style={{ flex: 1, minWidth: 0 }}>
            <h2 className='sb-dialog__title'>{title}</h2>
            {description && <p className='sb-dialog__desc'>{description}</p>}
          </div>
          {onClose && <IconButton icon='close' label='Đóng' size='sm' tooltip={false} onClick={onClose} />}
        </div>
        {children && <div className='sb-dialog__body'>{children}</div>}
        {footer && <div className='sb-dialog__foot'>{footer}</div>}
      </div>
    </div>
  )
  // Gắn vào body để không bị cắt bởi overflow/z-index của layout cha
  return inline ? node : createPortal(node, document.body)
}
