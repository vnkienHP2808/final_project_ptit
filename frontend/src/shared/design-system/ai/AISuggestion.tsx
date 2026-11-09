import type { ReactNode } from 'react'
import { Icon } from '../core/Icon'

/** Dashed cyan block that places an AI proposal next to — but visibly apart from — saved business data. */
export interface AISuggestionProps {
  label?: ReactNode
  children?: ReactNode
  /** "Áp dụng" (opens a normal edit form, never writes silently) + "Bỏ qua" */
  actions?: ReactNode
  /** Set to null to hide the unsaved marker (only when already applied) */
  unsavedLabel?: ReactNode | null
}

export function AISuggestion({
  label = 'Gợi ý từ trợ lý',
  children,
  actions,
  unsavedLabel = 'Chưa lưu vào hệ thống'
}: AISuggestionProps) {
  return (
    <div className='sb-aisug'>
      <div className='sb-aisug__head'>
        <span className='sb-aisug__label'>
          <Icon name='bulb' size={13} />
          {label}
        </span>
        {unsavedLabel && (
          <span className='sb-aisug__unsaved'>
            <Icon name='info-circle' size={11} />
            {unsavedLabel}
          </span>
        )}
      </div>
      <div className='sb-aisug__body'>{children}</div>
      {actions && <div className='sb-aisug__actions'>{actions}</div>}
    </div>
  )
}
