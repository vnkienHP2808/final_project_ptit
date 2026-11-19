import type { KeyboardEvent } from 'react'
import { StatCard, type IconName } from '@/shared/design-system'
import type { LegalStatusFilter } from '@/shared/types/legal.type'
import type { LegalStats as LegalStatsValue, StatStatus } from '../../hooks/use-legal-stats'

interface LegalStatsProps {
  stats: LegalStatsValue
  isLoading: boolean
  selected?: LegalStatusFilter
  /** Người duyệt thấy thẻ "Chờ duyệt" nổi bật khi có việc */
  highlightQueue: boolean
  onSelect: (status?: LegalStatusFilter) => void
}

const CARDS: Array<{ status: StatStatus; label: string; hint: string; icon: IconName }> = [
  { status: 'active', label: 'Đang hiệu lực', hint: 'Trợ lý đang dùng để trả lời', icon: 'check-circle' },
  { status: 'awaiting_review', label: 'Chờ duyệt', hint: 'Bản nháp chưa công bố', icon: 'safety-certificate' },
  { status: 'superseded', label: 'Bị thay thế', hint: 'Đã có văn bản mới thay', icon: 'swap' },
  { status: 'expired', label: 'Hết hiệu lực', hint: 'Hết hạn hoặc bị bãi bỏ', icon: 'stop' }
]

/** Thẻ đếm bấm để lọc bảng; bấm lại thẻ đang chọn thì bỏ lọc (cùng kiểu thẻ ở trang Tài khoản) */
const LegalStats = ({ stats, isLoading, selected, highlightQueue, onSelect }: LegalStatsProps) => (
  <div className='grid grid-cols-2 gap-3 lg:grid-cols-4'>
    {CARDS.map((card) => {
      const active = selected === card.status
      const value = stats[card.status]
      const urgent = highlightQueue && card.status === 'awaiting_review' && !!value
      const toggle = () => onSelect(active ? undefined : card.status)
      const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault()
          toggle()
        }
      }
      return (
        <div
          key={card.status}
          role='button'
          tabIndex={0}
          aria-pressed={active}
          aria-label={`${card.label}: ${value ?? 'không rõ'} văn bản`}
          onClick={toggle}
          onKeyDown={onKeyDown}
          className={`rounded-card focus-visible:outline-border-focus cursor-pointer transition-shadow focus-visible:outline-2 focus-visible:outline-offset-2 ${
            active ? 'ring-border-focus ring-2' : urgent ? 'ring-status-attention-border ring-2' : 'hover:shadow-md'
          }`}
        >
          <StatCard
            label={card.label}
            value={isLoading || value === null ? '—' : value.toLocaleString('vi-VN')}
            icon={card.icon}
            footer={<span className='text-text-muted truncate text-xs'>{card.hint}</span>}
          />
        </div>
      )
    })}
  </div>
)

export default LegalStats
