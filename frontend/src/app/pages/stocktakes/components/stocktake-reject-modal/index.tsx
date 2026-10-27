import { useEffect, useState } from 'react'
import { Alert, Button, Flex, Input, Modal, Typography } from 'antd'
import { ExclamationCircleOutlined } from '@ant-design/icons'
import useNotificationHook from '@/shared/hook/useNotificationHook'

interface StocktakeRejectModalProps {
  open: boolean
  title: string
  onCancel: () => void
  onSubmit: (reason: string) => Promise<boolean>
}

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
    <Modal
      open={open}
      onCancel={onCancel}
      width={520}
      title={
        <Flex align='center' gap={8}>
          <ExclamationCircleOutlined className='text-rose-500' />
          <span>{title}</span>
        </Flex>
      }
      footer={
        <Flex justify='flex-end' gap={8}>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button danger type='primary' loading={isSubmitting} onClick={handleSubmit}>
            Từ chối phiếu
          </Button>
        </Flex>
      }
    >
      <div className='mt-4 flex flex-col gap-4'>
        <Alert
          type='warning'
          showIcon
          message='Tồn kho sẽ không bị điều chỉnh'
          description='Phiếu bị từ chối có thể được sửa lại số đếm và gửi duyệt lại.'
        />
        <div>
          <div className='mb-1.5 flex items-center justify-between gap-3'>
            <Typography.Text className='text-xs font-medium text-slate-500'>Lý do từ chối</Typography.Text>
            <span className='text-xs text-slate-400 tabular-nums'>{reason.length}/500</span>
          </div>
          <Input.TextArea
            autoFocus
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            placeholder='Ví dụ: Số đếm chưa khớp với biên bản kiểm kê'
            maxLength={500}
            autoSize={{ minRows: 3, maxRows: 5 }}
          />
        </div>
      </div>
    </Modal>
  )
}

export default StocktakeRejectModal
