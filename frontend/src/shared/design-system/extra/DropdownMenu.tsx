import {
  autoUpdate,
  flip,
  FloatingFocusManager,
  FloatingPortal,
  offset,
  shift,
  useClick,
  useDismiss,
  useFloating,
  useInteractions,
  useListNavigation,
  useRole,
  type Placement
} from '@floating-ui/react'
import { cloneElement, Fragment, useRef, useState, type ReactElement, type ReactNode } from 'react'
import { Icon } from '../core/Icon'
import type { IconName } from '../core/icon-map'
import { useLayer } from '../internal/useLayer'

export type DropdownItem =
  | {
      type?: 'item'
      key: string
      label: ReactNode
      icon?: IconName
      danger?: boolean
      disabled?: boolean
      onSelect?: () => void
    }
  | { type: 'divider'; key: string }

export interface DropdownMenuProps {
  /** Nút mở menu; phải nhận được ref (thẻ HTML hoặc Button/IconButton) */
  trigger: ReactElement
  items: DropdownItem[]
  placement?: Placement
}

export function DropdownMenu({ trigger, items, placement = 'bottom-end' }: DropdownMenuProps) {
  const [open, setOpen] = useState(false)
  const [activeIndex, setActiveIndex] = useState<number | null>(null)
  const listRef = useRef<Array<HTMLElement | null>>([])
  const actionable = items.filter((it) => it.type !== 'divider')
  const triggerProps = trigger.props as Record<string, unknown>
  const disabledIndices = actionable.flatMap((it, i) => (it.disabled ? [i] : []))

  const { refs, floatingStyles, context } = useFloating({
    open,
    onOpenChange: setOpen,
    placement,
    middleware: [offset(6), flip({ padding: 8 }), shift({ padding: 8 })],
    whileElementsMounted: autoUpdate
  })
  const { getReferenceProps, getFloatingProps, getItemProps } = useInteractions([
    useClick(context),
    useDismiss(context, { escapeKey: false }),
    useRole(context, { role: 'menu' }),
    useListNavigation(context, { listRef, activeIndex, onNavigate: setActiveIndex, disabledIndices })
  ])
  useLayer(open, () => setOpen(false))

  let index = -1
  return (
    <>
      {cloneElement(trigger, getReferenceProps({ ref: refs.setReference, ...triggerProps }))}
      {open && (
        <FloatingPortal>
          <FloatingFocusManager context={context} modal={false} initialFocus={-1}>
            <div ref={refs.setFloating} className='sb-float sb-menu' style={floatingStyles} {...getFloatingProps()}>
              {items.map((it) => {
                if (it.type === 'divider') return <div key={it.key} className='sb-menu__divider' role='separator' />
                index += 1
                const i = index
                return (
                  <Fragment key={it.key}>
                    <button
                      type='button'
                      role='menuitem'
                      className={['sb-menu__item', it.danger && 'sb-menu__item--danger'].filter(Boolean).join(' ')}
                      aria-disabled={it.disabled || undefined}
                      tabIndex={activeIndex === i ? 0 : -1}
                      {...getItemProps({
                        ref: (node) => {
                          listRef.current[i] = node
                        },
                        onClick: () => {
                          if (it.disabled) return
                          setOpen(false)
                          it.onSelect?.()
                        }
                      })}
                    >
                      {it.icon && <Icon name={it.icon} size={14} />}
                      <span>{it.label}</span>
                    </button>
                  </Fragment>
                )
              })}
            </div>
          </FloatingFocusManager>
        </FloatingPortal>
      )}
    </>
  )
}
