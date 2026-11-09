import { useEffect, useState } from 'react'
import { Alert, Button, Dialog, Field, Textarea } from '@/shared/design-system'
import useNotificationHook from '@/shared/hook/useNotificationHook'

interface StocktakeRejectModalProps {
  open: boolean
  title: string
  onCancel: () => void
  onSubmit: (reason: string) => Promise<boolean>
}

const REASON_MAX_LENGTH = 500

const StocktakeRejectModal = ({ open, title, onCancel, onSubmit }: StocktakeRejectModalProps) => {
  const { showError } = useNotificationHook()
  const [reason, setReason] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  useEffect(() => {
    if (open) setReason('')
  }, [open])

  const handleSubmit = async () => {
    const value = reason.trim()
    if (!value) {
      showError('Vui lòng nhập lý do từ chối')
      return
    }

    setIsSubmitting(true)
    try {
      await onSubmit(value)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <Dialog
      open={open}
      onClose={onCancel}
      size='md'
      icon='exclamation-circle'
      tone='danger'
      title={title}
      footer={
        <>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button variant='danger' loading={isSubmitting} onClick={() => void handleSubmit()}>
            Từ chối phiếu
          </Button>
        </>
      }
    >
      <div className='flex flex-col gap-4'>
        <Alert tone='warning' title='Tồn kho sẽ không bị điều chỉnh'>
          Phiếu bị từ chối có thể được sửa lại số đếm và gửi duyệt lại.
        </Alert>
        <Field label='Lý do từ chối' htmlFor='stocktake-reject-reason' hint={`${reason.length}/${REASON_MAX_LENGTH}`}>
          <Textarea
            id='stocktake-reject-reason'
            data-autofocus
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            placeholder='Ví dụ: Số đếm chưa khớp với biên bản kiểm kê'
            maxLength={REASON_MAX_LENGTH}
            rows={3}
          />
        </Field>
      </div>
    </Dialog>
  )
}

export default StocktakeRejectModal
