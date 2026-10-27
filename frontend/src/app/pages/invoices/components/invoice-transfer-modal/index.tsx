import { useEffect, useState } from 'react'
import { Alert, Button, Descriptions, Flex, Image, Modal, Tag, Typography } from 'antd'
import { CheckCircleOutlined, CloseCircleOutlined, CopyOutlined, QrcodeOutlined } from '@ant-design/icons'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import type { InitTransferResponse } from '@/shared/types/invoice.type'
import { formatCurrency } from '@/shared/utils/number.util'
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
    <Modal
      open={Boolean(info)}
      onCancel={onClose}
      width={620}
      title={
        <Flex align='center' gap={8}>
          <QrcodeOutlined className='text-sky-500' />
          <span>Chờ khách chuyển khoản</span>
        </Flex>
      }
      footer={
        info ? (
          <Flex justify='space-between' gap={8} wrap>
            <Button onClick={onClose}>Đóng</Button>
            <Flex gap={8}>
              <Button
                danger
                icon={<CloseCircleOutlined />}
                loading={loadingInvoiceId === info.invoiceId}
                onClick={() => onCancel(info.invoiceId)}
              >
                Hủy hóa đơn
              </Button>
              <Button
                type='primary'
                icon={<CheckCircleOutlined />}
                loading={loadingInvoiceId === info.invoiceId}
                onClick={() => onConfirm(info.invoiceId)}
              >
                Xác nhận đã nhận tiền
              </Button>
            </Flex>
          </Flex>
        ) : null
      }
    >
      {info && (
        <div className='mt-4 flex flex-col gap-4'>
          {isExpired ? (
            <Alert
              type='warning'
              showIcon
              message='QR đã hết hạn'
              description='Hóa đơn chờ chuyển khoản quá 10 phút sẽ bị hệ thống tự hủy. Nếu khách đã chuyển tiền, hãy xác nhận ngay; nếu chưa, hãy hủy và tạo đơn mới.'
            />
          ) : (
            <Alert
              type='info'
              showIcon
              message={`Mã QR còn hiệu lực ${formatCountdown(remainingSeconds)}`}
              description='Cho khách quét mã bằng ứng dụng ngân hàng. Hóa đơn sẽ tự hoàn tất khi hệ thống nhận được tiền.'
            />
          )}

          <Flex justify='center'>
            <div className='rounded-2xl border border-slate-200 bg-white p-4 shadow-sm'>
              <Image
                src={`https://api.qrserver.com/v1/create-qr-code/?size=260x260&data=${encodeURIComponent(info.qrPayload)}`}
                alt={`QR chuyển khoản hóa đơn ${info.invoiceCode}`}
                width={260}
                height={260}
                preview={false}
                className='rounded-xl'
              />
            </div>
          </Flex>

          <Descriptions bordered size='small' column={{ xs: 1, sm: 2 }}>
            <Descriptions.Item label='Mã hóa đơn'>
              <Typography.Text strong>{info.invoiceCode}</Typography.Text>
            </Descriptions.Item>
            <Descriptions.Item label='Trạng thái'>
              <Tag color='gold'>Chờ thanh toán</Tag>
            </Descriptions.Item>
            <Descriptions.Item label='Số tiền cần chuyển'>
              <Typography.Text strong className='text-sky-600'>
                {formatCurrency(Number(info.amount))}
              </Typography.Text>
            </Descriptions.Item>
            <Descriptions.Item label='Tổng hóa đơn'>{formatCurrency(Number(info.totalAmount))}</Descriptions.Item>
            <Descriptions.Item label='Nội dung chuyển khoản' span={2}>
              {info.description || info.invoiceCode}
            </Descriptions.Item>
          </Descriptions>

          <div className='rounded-xl border border-dashed border-slate-300 bg-slate-50/70 p-3'>
            <Flex align='center' justify='space-between' gap={8} wrap>
              <Typography.Text type='secondary' className='text-xs'>
                Nội dung QR (dùng khi không quét được mã)
              </Typography.Text>
              <Button size='small' icon={<CopyOutlined />} onClick={handleCopyPayload}>
                Sao chép
              </Button>
            </Flex>
            <Typography.Paragraph className='mt-2 !mb-0 font-mono text-xs break-all text-slate-600'>
              {info.qrPayload}
            </Typography.Paragraph>
          </div>
        </div>
      )}
    </Modal>
  )
}

export default InvoiceTransferModal
