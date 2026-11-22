import { useEffect, useState } from 'react'
import { Button, Dialog, Field, Textarea } from '@/shared/design-system'
import type { TaxAlert } from '@/shared/types/tax-alert.type'
import { REASON_MAX_LENGTH } from '../../tax-alert.constant'
import { productLabel } from '../../tax-alert.util'

interface TaxAlertDismissDialogProps {
  alert: TaxAlert | null
  onClose: () => void
  /** true khi xong (đóng hộp), false để giữ hộp cho người dùng sửa */
  onSubmit: (reason: string) => Promise<boolean>
}

/** Bỏ qua cảnh báo: AI bắt buộc lý do (lần quét sau không báo lại sản phẩm này cho tới khi sản phẩm đổi) */
const TaxAlertDismissDialog = ({ alert, onClose, onSubmit }: TaxAlertDismissDialogProps) => {
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => setReason(''), [alert])

  const trimmed = reason.trim()
  const submit = async () => {
    if (!trimmed) return
    setBusy(true)
    const done = await onSubmit(trimmed)
    setBusy(false)
    if (done) onClose()
  }

  return (
    <Dialog
      open={!!alert}
      onClose={busy ? undefined : onClose}
      title='Bỏ qua cảnh báo'
      description={alert ? `Giữ nguyên loại thuế hiện tại của "${productLabel(alert)}".` : undefined}
      icon='minus-circle'
      tone='warning'
      size='md'
      footer={
        <>
          <Button onClick={onClose} disabled={busy}>
            Hủy
          </Button>
          <Button variant='primary' loading={busy} disabled={!trimmed} onClick={() => void submit()}>
            Bỏ qua cảnh báo
          </Button>
        </>
      }
    >
      <Field
        label='Lý do'
        required
        htmlFor='tax-alert-dismiss-reason'
        hint='Bắt buộc. Lưu cùng cảnh báo để kế toán khác biết vì sao giữ mức hiện tại.'
      >
        <Textarea
          id='tax-alert-dismiss-reason'
          data-autofocus
          rows={3}
          maxLength={REASON_MAX_LENGTH}
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          placeholder='Vd. Đã đối chiếu hợp đồng và văn bản hướng dẫn, giữ mức hiện tại'
        />
      </Field>
    </Dialog>
  )
}

export default TaxAlertDismissDialog
