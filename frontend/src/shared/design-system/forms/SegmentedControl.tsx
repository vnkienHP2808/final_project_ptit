import { Icon } from '../core/Icon'
import type { IconName } from '../core/icon-map'

export interface SegmentedOption {
  value: string
  label: string
  icon?: IconName
  count?: number
}

export interface SegmentedControlProps {
  options: SegmentedOption[]
  value: string
  onChange?: (value: string) => void
  ariaLabel?: string
  block?: boolean
}

export function SegmentedControl({ options = [], value, onChange, ariaLabel, block = false }: SegmentedControlProps) {
  return (
    <div className={'sb-seg' + (block ? ' sb-seg--block' : '')} role='group' aria-label={ariaLabel}>
      {options.map((o) => (
        <button
          key={o.value}
          type='button'
          className='sb-seg__item'
          aria-pressed={value === o.value}
          onClick={() => onChange?.(o.value)}
        >
          {o.icon && <Icon name={o.icon} size={13} />}
          {o.label}
          {o.count !== undefined && <span className='sb-seg__count'>{o.count}</span>}
        </button>
      ))}
    </div>
  )
}
