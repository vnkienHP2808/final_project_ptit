import { useEffect, useState } from 'react'
import { Button, Dialog, Field, Textarea, type IconName } from '@/shared/design-system'

export interface ReasonRequest {
  title: string
  description: string
  confirmText: string
  icon: IconName
  tone?: 'info' | 'warning' | 'danger'
  /** Ghi chú không bắt buộc (vd. bỏ qua đề xuất): bỏ yêu cầu độ dài tối thiểu, đổi nhãn ô */
  optional?: boolean
  /** Trả về true khi xong (đóng hộp), false để giữ hộp cho người dùng sửa */
  onConfirm: (reason: string) => Promise<boolean>
}

const MIN_REASON = 5

/** Hộp hỏi lý do cho các thao tác có ghi nhật ký (ngừng dùng, dùng lại, khôi phục, từ chối) */
const LegalReasonDialog = ({ request, onClose }: { request: ReasonRequest | null; onClose: () => void }) => {
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => setReason(''), [request])

  const submit = async () => {
    if (!request) return
    setBusy(true)
    const done = await request.onConfirm(reason.trim())
    setBusy(false)
    if (done) onClose()
  }

  const short = !request?.optional && reason.trim().length < MIN_REASON
  return (
    <Dialog
      open={!!request}
      onClose={busy ? undefined : onClose}
      title={request?.title ?? ''}
      description={request?.description}
      icon={request?.icon}
      tone={request?.tone}
      size='md'
      footer={
        <>
          <Button onClick={onClose} disabled={busy}>
            Hủy
          </Button>
          <Button
            variant={request?.tone === 'danger' ? 'danger' : 'primary'}
            loading={busy}
            disabled={short}
            onClick={() => void submit()}
          >
            {request?.confirmText}
          </Button>
        </>
      }
    >
      <Field
        label={request?.optional ? 'Ghi chú' : 'Lý do'}
        required={!request?.optional}
        htmlFor='legal-reason'
        hint={request?.optional ? 'Không bắt buộc.' : 'Ghi vào nhật ký của văn bản, người khác xem được.'}
      >
        <Textarea
          id='legal-reason'
          rows={3}
          maxLength={500}
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          placeholder='Vd. Đã có Thông tư mới thay thế từ 01/01/2027'
        />
      </Field>
    </Dialog>
  )
}

export default LegalReasonDialog
