import type { KeyboardEvent } from 'react'
import { StatCard } from '@/shared/design-system'
import type { TaxAlertSeverity } from '@/shared/types/tax-alert.type'
import type { TaxAlertStats as Stats } from '../../hooks/use-tax-alert-stats'
import { SEVERITY_META, SEVERITY_ORDER } from '../../tax-alert.constant'

interface TaxAlertStatsProps {
  stats: Stats
  isLoading: boolean
  /** Mức độ đang lọc khi bảng đang xem cảnh báo chờ xử lý */
  selected?: TaxAlertSeverity
  onSelect: (severity?: TaxAlertSeverity) => void
}

const HINTS: Record<TaxAlertSeverity, string> = {
  high: 'Ưu tiên xử lý trước',
  medium: 'Cần kế toán xem lại',
  low: 'Mức lệch nhỏ'
}

/** Cảnh báo chờ xử lý theo mức độ; bấm thẻ để lọc bảng, bấm lại thẻ đang chọn thì bỏ lọc (như Kho luật) */
const TaxAlertStats = ({ stats, isLoading, selected, onSelect }: TaxAlertStatsProps) => (
  <div className='grid grid-cols-1 gap-3 sm:grid-cols-3'>
    {SEVERITY_ORDER.map((severity) => {
      const meta = SEVERITY_META[severity]
      const value = stats[severity]
      const active = selected === severity
      const toggle = () => onSelect(active ? undefined : severity)
      const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault()
          toggle()
        }
      }
      return (
        <div
          key={severity}
          role='button'
          tabIndex={0}
          aria-pressed={active}
          aria-label={`Mức ${meta.label.toLowerCase()}: ${value ?? 'không rõ'} cảnh báo chờ xử lý`}
          onClick={toggle}
          onKeyDown={onKeyDown}
          className={`rounded-card focus-visible:outline-border-focus cursor-pointer transition-shadow focus-visible:outline-2 focus-visible:outline-offset-2 ${
            active ? 'ring-border-focus ring-2' : 'hover:shadow-md'
          }`}
        >
          <StatCard
            label={`Mức ${meta.label.toLowerCase()}`}
            icon={meta.icon}
            value={isLoading || value === null ? '—' : value.toLocaleString('vi-VN')}
            footer={<span className='text-text-muted truncate text-xs'>{HINTS[severity]}</span>}
          />
        </div>
      )
    })}
  </div>
)

export default TaxAlertStats
