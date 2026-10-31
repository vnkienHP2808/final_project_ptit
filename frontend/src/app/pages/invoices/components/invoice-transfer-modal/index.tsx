import { useEffect, useState } from 'react'
import { Alert, Button, DescriptionList, Dialog, Money, StatusBadge } from '@/shared/design-system'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import type { InitTransferResponse } from '@/shared/types/invoice.type'
import { getRemainingSeconds } from '../../invoice.util'

interface InvoiceTransferModalProps {
  info: InitTransferResponse | null
  loadingInvoiceId: number | null
  onClose: () => void
  onConfirm: (id: number) => void
  onCancel: (id: number) => void
}

const formatCountdown = (seconds: number) => {
  const safeSeconds = Math.max(0, seconds)
  const minutes = Math.floor(safeSeconds / 60)
  const remainder = safeSeconds % 60
  return `${String(minutes).padStart(2, '0')}:${String(remainder).padStart(2, '0')}`
}

const InvoiceTransferModal = ({ info, loadingInvoiceId, onClose, onConfirm, onCancel }: InvoiceTransferModalProps) => {
  const { showSuccess, showError } = useNotificationHook()
  const [, setTick] = useState(0)

  // Mỗi giây render lại để tính lại thời gian còn lại từ expiresAt, tránh lệch khi modal mở lại
  useEffect(() => {
    if (!info) return
    const timer = window.setInterval(() => setTick((tick) => tick + 1), 1000)
    return () => window.clearInterval(timer)
  }, [info])

  const remainingSeconds = info ? getRemainingSeconds(info.expiresAt) : 0
  const isExpired = remainingSeconds <= 0
  const isBusy = info !== null && loadingInvoiceId === info.invoiceId

  const handleCopyPayload = async () => {
    if (!info) return
    try {
      await navigator.clipboard.writeText(info.qrPayload)
      showSuccess('Đã sao chép nội dung QR')
    } catch {
      showError('Không sao chép được nội dung QR. Vui lòng thử lại.')
    }
  }

  return (
    <Dialog
      open={Boolean(info)}
      onClose={onClose}
      size='md'
      icon='qrcode'
      title='Chờ khách chuyển khoản'
      footer={
        info ? (
          <>
            <Button onClick={onClose} className='mr-auto'>
              Đóng
            </Button>
            <Button variant='danger' icon='close-circle' loading={isBusy} onClick={() => onCancel(info.invoiceId)}>
              Hủy hóa đơn
            </Button>
            <Button variant='primary' icon='check-circle' loading={isBusy} onClick={() => onConfirm(info.invoiceId)}>
              Xác nhận đã nhận tiền
            </Button>
          </>
        ) : null
      }
    >
      {info && (
        <div className='flex flex-col gap-4'>
          {isExpired ? (
            <Alert tone='warning' title='QR đã hết hạn'>
              Hóa đơn chờ chuyển khoản quá 10 phút sẽ bị hệ thống tự hủy. Nếu khách đã chuyển tiền, hãy xác nhận ngay;
              nếu chưa, hãy hủy và tạo đơn mới.
            </Alert>
          ) : (
            <Alert tone='info' title={`Mã QR còn hiệu lực ${formatCountdown(remainingSeconds)}`}>
              Hệ thống đang kiểm tra trạng thái thanh toán…
            </Alert>
          )}

          <div className='flex justify-center'>
            <div className='rounded-card border-border-subtle bg-surface-card border p-4'>
              <img
                src={`https://api.qrserver.com/v1/create-qr-code/?size=260x260&data=${encodeURIComponent(info.qrPayload)}`}
                alt={`QR chuyển khoản hóa đơn ${info.invoiceCode}`}
                width={260}
                height={260}
                className='rounded-control block'
              />
            </div>
          </div>

          <DescriptionList
            layout='stacked'
            items={[
              { label: 'Mã hóa đơn', value: <span className='sb-mono font-semibold'>{info.invoiceCode}</span> },
              { label: 'Trạng thái', value: <StatusBadge kind='invoice' status='DRAFT' /> },
              { label: 'Số tiền cần chuyển', value: <Money value={Number(info.amount)} strong /> },
              { label: 'Tổng hóa đơn', value: <Money value={Number(info.totalAmount)} /> },
              { label: 'Nội dung chuyển khoản', value: info.description || info.invoiceCode }
            ]}
          />

          <div className='rounded-card border-border-default bg-surface-subtle border border-dashed p-3'>
            <div className='flex flex-wrap items-center justify-between gap-2'>
              <span className='text-text-secondary text-xs'>Nội dung QR (dùng khi không quét được mã)</span>
              <Button size='sm' icon='copy' onClick={() => void handleCopyPayload()}>
                Sao chép
              </Button>
            </div>
            <p className='sb-mono text-text-secondary mt-2 mb-0 text-xs break-all'>{info.qrPayload}</p>
          </div>
        </div>
      )}
    </Dialog>
  )
}

export default InvoiceTransferModal
