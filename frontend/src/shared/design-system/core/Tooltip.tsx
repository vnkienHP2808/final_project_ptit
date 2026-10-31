import type { ReactNode } from 'react'

export interface TooltipProps {
  content: ReactNode
  placement?: 'top' | 'right'
  children: ReactNode
}

export function Tooltip({ content, placement = 'top', children }: TooltipProps) {
  return (
    <span className={'sb-tooltip' + (placement === 'right' ? ' sb-tooltip--right' : '')}>
      {children}
      <span className='sb-tooltip__bubble' role='tooltip'>
        {content}
      </span>
    </span>
  )
}
