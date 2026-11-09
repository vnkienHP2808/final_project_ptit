import { cloneElement, isValidElement, useId, useState, type AriaAttributes, type ReactNode } from 'react'
import {
  autoUpdate,
  flip,
  FloatingPortal,
  offset,
  shift,
  useDismiss,
  useFloating,
  useFocus,
  useHover,
  useInteractions
} from '@floating-ui/react'

export interface TooltipProps {
  content: ReactNode
  placement?: 'top' | 'right'
  children: ReactNode
}

export function Tooltip({ content, placement = 'top', children }: TooltipProps) {
  const [open, setOpen] = useState(false)
  const id = useId()
  const { refs, floatingStyles, context } = useFloating({
    open,
    onOpenChange: setOpen,
    placement,
    strategy: 'fixed',
    middleware: [offset(6), flip({ padding: 8 }), shift({ padding: 8 })],
    whileElementsMounted: autoUpdate
  })
  const hover = useHover(context, { move: false })
  const focus = useFocus(context)
  const dismiss = useDismiss(context, { outsidePress: false })
  const { getReferenceProps, getFloatingProps } = useInteractions([hover, focus, dismiss])
  const target = isValidElement<AriaAttributes>(children)
    ? cloneElement(children, {
        'aria-describedby': open
          ? [children.props['aria-describedby'], id].filter(Boolean).join(' ')
          : children.props['aria-describedby']
      })
    : children

  return (
    <>
      <span ref={refs.setReference} className='sb-tooltip' {...getReferenceProps()}>
        {target}
      </span>
      {open && (
        <FloatingPortal>
          <span
            ref={refs.setFloating}
            className='sb-tooltip__bubble'
            style={floatingStyles}
            {...getFloatingProps({ id, role: 'tooltip' })}
          >
            {content}
          </span>
        </FloatingPortal>
      )}
    </>
  )
}
