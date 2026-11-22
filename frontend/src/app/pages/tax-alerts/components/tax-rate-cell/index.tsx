import { Icon } from '@/shared/design-system'
import type { TaxAlert } from '@/shared/types/tax-alert.type'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import { rateText } from '@/shared/utils/tax-rate.util'

interface TaxRateCellProps {
  alert: TaxAlert
  /** Danh mục loại thuế theo id, để hiện tên loại thuế đang gắn / được đề xuất */
  categories: Map<number, TaxCategory>
}

const categoryName = (categories: Map<number, TaxCategory>, id: number | null) =>
  id === null ? null : (categories.get(id)?.name ?? null)

/** "10% · Chịu thuế → 5% · Chịu thuế", dòng dưới là tên loại thuế trong ERP nếu biết */
const TaxRateCell = ({ alert, categories }: TaxRateCellProps) => {
  const current = rateText(alert.current_rate, alert.current_treatment) ?? 'Chưa gắn loại thuế'
  const suggested = rateText(alert.suggested_rate, alert.suggested_treatment)
  const currentName = categoryName(categories, alert.current_tax_category_id)
  const suggestedName = categoryName(categories, alert.suggested_tax_category_id)
  return (
    <div className='flex min-w-0 flex-col gap-0.5'>
      <div className='flex flex-wrap items-center gap-1.5 text-sm'>
        <span className='text-text-secondary sb-num'>{current}</span>
        <Icon name='arrow-right' size={12} className='text-text-muted' aria-hidden />
        {suggested ? (
          <span className='text-text-strong sb-num font-semibold'>{suggested}</span>
        ) : (
          <span className='text-text-muted text-xs italic'>Chưa có đề xuất</span>
        )}
      </div>
      {(currentName || suggestedName) && (
        <div className='text-text-muted truncate text-xs'>
          {[currentName, suggestedName].filter(Boolean).join(' → ')}
        </div>
      )}
    </div>
  )
}

export default TaxRateCell
