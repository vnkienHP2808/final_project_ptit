import { Button, Dialog, Textarea } from '@/shared/design-system'
import type { LeaveRequest } from '@/shared/types/leave-request.type'

interface LeaveRequestRejectModalProps {
  target: LeaveRequest | null
  reason: string
  isRejecting: boolean
  onReasonChange: (reason: string) => void
  onCancel: () => void
  onSubmit: () => void
}

const REASON_MAX = 500

// Hộp nhập lý do cũng là bước xác nhận từ chối: nút "Từ chối" màu đỏ, Esc/Hủy thì không gửi gì
const LeaveRequestRejectModal = ({
  target,
  reason,
  isRejecting,
  onReasonChange,
  onCancel,
  onSubmit
}: LeaveRequestRejectModalProps) => (
  <Dialog
    open={Boolean(target)}
    size='sm'
    tone='danger'
    icon='close-circle'
    title={target ? `Từ chối đơn của ${target.employee.fullName}` : 'Từ chối đơn nghỉ phép'}
    onClose={isRejecting ? undefined : onCancel}
    footer={
      <>
        <Button variant='secondary' onClick={onCancel} disabled={isRejecting}>
          Hủy
        </Button>
        <Button variant='danger' loading={isRejecting} onClick={onSubmit}>
          Từ chối
        </Button>
      </>
    }
  >
    <Textarea
      rows={3}
      maxLength={REASON_MAX}
      data-autofocus
      aria-label='Lý do từ chối'
      placeholder='Nhập lý do từ chối (bắt buộc)'
      value={reason}
      onChange={(event) => onReasonChange(event.target.value)}
    />
    <div className='text-text-muted mt-1.5 flex items-center justify-between gap-3 text-xs'>
      <span>Lý do sẽ được gửi tới nhân viên.</span>
      <span className={reason.length >= REASON_MAX - 20 ? 'text-amber-600' : undefined}>
        {reason.length}/{REASON_MAX}
      </span>
    </div>
  </Dialog>
)

export default LeaveRequestRejectModal
