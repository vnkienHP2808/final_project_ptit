import { Button, Tooltip } from '@/shared/design-system'
import type { TaxAlert } from '@/shared/types/tax-alert.type'

const NO_SUGGESTION_HINT = 'Không có mức đề xuất: hãy chọn mức khác'

/** Ba nút trả lời một cảnh báo đang mở; dùng chung cho bảng và bảng chi tiết */
const TaxAlertActions = ({
  alert,
  busy,
  size = 'sm',
  onConfirm,
  onDismiss,
  onOverride
}: {
  alert: TaxAlert
  busy: boolean
  size?: 'sm' | 'md'
  onConfirm: (alert: TaxAlert) => void
  onDismiss: (alert: TaxAlert) => void
  onOverride: (alert: TaxAlert) => void
}) => {
  const canConfirm = alert.suggested_rate !== null && alert.suggested_rate !== undefined
  const confirmButton = (
    <Button
      size={size}
      variant='primary'
      icon='check'
      disabled={!canConfirm || busy}
      loading={busy}
      onClick={() => onConfirm(alert)}
    >
      Xác nhận
    </Button>
  )
  return (
    <div className='flex flex-wrap justify-end gap-1'>
      {canConfirm ? confirmButton : <Tooltip content={NO_SUGGESTION_HINT}>{confirmButton}</Tooltip>}
      <Button size={size} variant='secondary' icon='swap' disabled={busy} onClick={() => onOverride(alert)}>
        Chọn mức khác
      </Button>
      <Button size={size} variant='ghost' icon='minus-circle' disabled={busy} onClick={() => onDismiss(alert)}>
        Bỏ qua
      </Button>
    </div>
  )
}

export default TaxAlertActions
