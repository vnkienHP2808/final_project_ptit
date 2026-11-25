import type { ReactNode } from 'react'
import { Button } from '../core/Button'
import { Tag } from '../core/Tag'

export interface FilterChip {
  key: string
  label: ReactNode
  onRemove?: () => void
}

export interface FilterBarProps {
  /** Search Input, Select filters, SegmentedControl… each wrapped in Field for a label */
  children?: ReactNode
  actions?: ReactNode
  /** Active filters shown as removable chips */
  chips?: FilterChip[]
  onReset?: () => void
  /** e.g. "248 sản phẩm" */
  resultLabel?: ReactNode
}

export function FilterBar({ children, actions, chips = [], onReset, resultLabel }: FilterBarProps) {
  return (
    <div className='sb-filterbar'>
      <div className='sb-filterbar__fields'>{children}</div>
      <div className='sb-filterbar__actions'>
        {resultLabel && (
          <span style={{ fontSize: 'var(--text-xs)', color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>
            {resultLabel}
          </span>
        )}
        {onReset && (
          <Button variant='ghost' size='sm' icon='undo' onClick={onReset} disabled={!chips.length}>
            Xóa lọc
          </Button>
        )}
        {actions}
      </div>
      {chips.length > 0 && (
        <div className='sb-filterbar__chips'>
          Đang lọc:
          {chips.map((c) => (
            <Tag key={c.key} onRemove={c.onRemove}>
              {c.label}
            </Tag>
          ))}
        </div>
      )}
    </div>
  )
}
