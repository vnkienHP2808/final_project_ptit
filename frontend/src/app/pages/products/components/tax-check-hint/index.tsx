import { Alert, Button, Icon } from '@/shared/design-system'
import type { TaxCheckResponse } from '@/shared/types/tax-alert.type'
import { rateText } from '@/shared/utils/tax-rate.util'

interface TaxCheckHintProps {
  result: TaxCheckResponse | null
  /** Loại thuế đang chọn trong form, để không mời "dùng" chính loại đang chọn */
  currentTaxCategoryId?: number
  onApply: (taxCategoryId: number) => void
}

/** Gợi ý dưới ô Mức VAT theo kết quả /ai/tax/check: lệch thì cảnh báo kèm mức đề xuất, khớp thì dòng nhỏ báo ổn */
const TaxCheckHint = ({ result, currentTaxCategoryId, onApply }: TaxCheckHintProps) => {
  if (!result) return null

  if (result.verdict === 'ok') {
    return (
      <span className='text-status-success-fg inline-flex items-center gap-1 text-xs' role='status'>
        <Icon name='check-circle' size={12} />
        Mức VAT khớp quy tắc thuế đã biết
      </span>
    )
  }

  // pending: lượt quét sau mới kết luận được, không làm phiền người nhập
  if (result.verdict !== 'mismatch') return null

  const suggested = rateText(result.suggested_rate, result.suggested_treatment)
  const suggestedId = result.suggested_tax_category_id
  const canApply = suggestedId !== null && suggestedId !== currentTaxCategoryId
  return (
    <Alert
      tone='warning'
      title='Mức VAT có thể chưa đúng'
      actions={
        canApply && (
          <Button size='sm' variant='secondary' icon='swap' onClick={() => onApply(suggestedId)}>
            Dùng loại thuế đề xuất
          </Button>
        )
      }
    >
      <div className='flex flex-col gap-1'>
        {result.reasoning && <span>{result.reasoning}</span>}
        {suggested && (
          <span>
            Mức đề xuất: <strong className='sb-num'>{suggested}</strong>
          </span>
        )}
        <span className='text-text-muted text-xs'>Chỉ là gợi ý, vẫn lưu được với mức đang chọn.</span>
      </div>
    </Alert>
  )
}

export default TaxCheckHint
