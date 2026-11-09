import type { CSSProperties } from 'react'
import { Icon } from '../core/Icon'
import type { IconName } from '../core/icon-map'

export interface TabItem {
  value: string
  label: string
  icon?: IconName
  count?: number
}

export interface TabsProps {
  tabs: TabItem[]
  value: string
  onChange?: (value: string) => void
  style?: CSSProperties
}

export function Tabs({ tabs = [], value, onChange, style }: TabsProps) {
  return (
    <div className='sb-tabs' role='tablist' style={style}>
      {tabs.map((t) => (
        <button
          key={t.value}
          type='button'
          role='tab'
          className='sb-tabs__tab'
          aria-selected={value === t.value}
          onClick={() => onChange?.(t.value)}
        >
          {t.icon && <Icon name={t.icon} size={14} />}
          {t.label}
          {t.count !== undefined && <span className='sb-tabs__count'>{t.count}</span>}
        </button>
      ))}
    </div>
  )
}
