import { useEffect, useState } from 'react'
import { Button, Dialog, Field, Select, Textarea } from '@/shared/design-system'
import type { TaxAlert } from '@/shared/types/tax-alert.type'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import { formatRate, rateText } from '@/shared/utils/tax-rate.util'
import { REASON_MAX_LENGTH } from '../../tax-alert.constant'
import { productLabel } from '../../tax-alert.util'

interface TaxAlertOverrideDialogProps {
  alert: TaxAlert | null
  /** Loại thuế của ERP (Java chỉ có loại thuế GTGT) */
  categories: TaxCategory[]
  isLoading: boolean
  onClose: () => void
  /** true khi xong (đóng hộp), false để giữ hộp cho người dùng sửa */
  onSubmit: (taxCategoryId: number, reason: string) => Promise<boolean>
}

/** Chọn mức khác: kế toán chọn một loại thuế có sẵn, Java gắn loại đó cho sản phẩm */
const TaxAlertOverrideDialog = ({ alert, categories, isLoading, onClose, onSubmit }: TaxAlertOverrideDialogProps) => {
  const [taxCategoryId, setTaxCategoryId] = useState<number | null>(null)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    setReason('')
    setTaxCategoryId(null)
  }, [alert])

  const submit = async () => {
    if (taxCategoryId === null) return
    setBusy(true)
    const done = await onSubmit(taxCategoryId, reason.trim())
    setBusy(false)
    if (done) onClose()
  }

  // Không gợi ý lại loại thuế sản phẩm đang dùng
  const options = categories
    .filter((category) => category.id !== alert?.current_tax_category_id)
    .map((category) => ({ value: category.id, label: `${category.name} (${formatRate(category.rate) ?? '—'})` }))
  const current = alert ? rateText(alert.current_rate, alert.current_treatment) : null

  return (
    <Dialog
      open={!!alert}
      onClose={busy ? undefined : onClose}
      title='Chọn mức thuế khác'
      description={
        alert
          ? `Đổi loại thuế của "${productLabel(alert)}"${current ? ` (đang là ${current})` : ''} sang loại bạn chọn.`
          : undefined
      }
      icon='swap'
      size='md'
      footer={
        <>
          <Button onClick={onClose} disabled={busy}>
            Hủy
          </Button>
          <Button variant='primary' loading={busy} disabled={taxCategoryId === null} onClick={() => void submit()}>
            Đổi loại thuế
          </Button>
        </>
      }
    >
      <div className='flex flex-col gap-4'>
        <Field
          label='Loại thuế'
          required
          htmlFor='tax-alert-override-category'
          hint={
            isLoading
              ? 'Đang tải danh mục loại thuế…'
              : options.length === 0
                ? 'Chưa có loại thuế nào khác: hãy tạo ở trang Mức thuế VAT.'
                : undefined
          }
        >
          <Select
            id='tax-alert-override-category'
            value={taxCategoryId ?? ''}
            onChange={(e) => setTaxCategoryId(e.target.value ? Number(e.target.value) : null)}
            placeholder='Chọn loại thuế'
            options={options}
          />
        </Field>
        <Field label='Lý do' htmlFor='tax-alert-override-reason' hint='Không bắt buộc.'>
          <Textarea
            id='tax-alert-override-reason'
            rows={3}
            maxLength={REASON_MAX_LENGTH}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder='Vd. Sản phẩm là thực phẩm tươi sống, thuộc diện 5%'
          />
        </Field>
      </div>
    </Dialog>
  )
}

export default TaxAlertOverrideDialog
