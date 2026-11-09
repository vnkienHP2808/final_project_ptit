import {
  autoUpdate,
  flip,
  FloatingFocusManager,
  FloatingPortal,
  offset as offsetMw,
  shift,
  useClick,
  useDismiss,
  useFloating,
  useInteractions,
  useRole,
  type Placement
} from '@floating-ui/react'
import { cloneElement, useState, type ReactElement, type ReactNode } from 'react'
import { useLayer } from '../internal/useLayer'

export interface PopoverProps {
  /** Điều khiển từ ngoài; bỏ trống thì Popover tự quản lý trạng thái mở */
  open?: boolean
  onOpenChange?: (open: boolean) => void
  /** Phần tử bấm để mở/đóng; phải nhận được ref (thẻ HTML hoặc component forwardRef như Button) */
  trigger: ReactElement
  children: ReactNode
  placement?: Placement
  offset?: number
  /** Vai trò ARIA của lớp nổi, mặc định 'dialog' */
  role?: 'dialog' | 'listbox' | 'menu'
  className?: string
}

export function Popover({
  open: openProp,
  onOpenChange,
  trigger,
  children,
  placement = 'bottom-start',
  offset = 6,
  role = 'dialog',
  className = ''
}: PopoverProps) {
  const [openState, setOpenState] = useState(false)
  const open = openProp ?? openState
  const setOpen = (v: boolean) => {
    if (!v) {
      // Đóng bằng Esc hoặc bấm ra ngoài: rời focus khỏi ô nhập bên trong trước khi lớp nổi bị gỡ,
      // để ô (NumberInput, DatePicker…) kịp kiểm tra chữ đang gõ và báo lỗi thay vì mất lặng lẽ
      const floating = refs.floating.current
      const active = document.activeElement
      if (floating && active instanceof HTMLElement && floating.contains(active)) active.blur()
    }
    if (openProp === undefined) setOpenState(v)
    onOpenChange?.(v)
  }
  const { refs, floatingStyles, context } = useFloating({
    open,
    onOpenChange: setOpen,
    placement,
    middleware: [offsetMw(offset), flip({ padding: 8 }), shift({ padding: 8 })],
    whileElementsMounted: autoUpdate
  })
  // Esc do useLayer xử lý để chỉ lớp trên cùng đóng; useDismiss chỉ lo bấm ra ngoài
  const dismiss = useDismiss(context, { escapeKey: false })
  const { getReferenceProps, getFloatingProps } = useInteractions([
    useClick(context),
    dismiss,
    useRole(context, { role })
  ])
  useLayer(open, () => setOpen(false))
  const triggerProps = trigger.props as Record<string, unknown>

  return (
    <>
      {cloneElement(trigger, getReferenceProps({ ref: refs.setReference, ...triggerProps }))}
      {open && (
        <FloatingPortal>
          <FloatingFocusManager context={context} modal={false} initialFocus={-1}>
            <div
              ref={refs.setFloating}
              className={'sb-float ' + className}
              style={floatingStyles}
              {...getFloatingProps()}
            >
              {children}
            </div>
          </FloatingFocusManager>
        </FloatingPortal>
      )}
    </>
  )
}
