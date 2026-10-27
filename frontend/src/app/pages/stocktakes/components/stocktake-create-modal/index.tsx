import { useEffect, useState } from 'react'
import { Alert, Button, DatePicker, Flex, Input, Modal, Select, Typography } from 'antd'
import { AuditOutlined } from '@ant-design/icons'
import dayjs, { type Dayjs } from 'dayjs'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import type { CreateStocktakeRequest } from '@/shared/types/stocktake.type'
import type { Warehouse } from '@/shared/types/warehouse.type'

interface StocktakeCreateModalProps {
  open: boolean
  warehouses: Warehouse[]
  defaultWarehouse?: Warehouse
  isWarehouseLoading: boolean
  onCancel: () => void
  onSubmit: (payload: CreateStocktakeRequest) => Promise<boolean>
}

const StocktakeCreateModal = ({
  open,
  warehouses,
  defaultWarehouse,
  isWarehouseLoading,
  onCancel,
  onSubmit
}: StocktakeCreateModalProps) => {
  const { showError } = useNotificationHook()
  const [warehouseId, setWarehouseId] = useState<number | undefined>(undefined)
  const [stocktakeDate, setStocktakeDate] = useState<Dayjs>(dayjs())
  const [note, setNote] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  useEffect(() => {
    if (!open) return
    setWarehouseId(undefined)
    setStocktakeDate(dayjs())
    setNote('')
  }, [open])

  // Danh sách kho có thể về sau khi modal mở; chỉ điền kho mặc định nếu người dùng chưa chọn
  useEffect(() => {
    if (open && defaultWarehouse) setWarehouseId((current) => current ?? defaultWarehouse.id)
  }, [open, defaultWarehouse])

  const handleSubmit = async () => {
    if (!warehouseId) {
      showError('Vui lòng chọn kho kiểm kê')
      return
    }

    setIsSubmitting(true)
    try {
      await onSubmit({
        warehouseId,
        stocktakeDate: stocktakeDate.format('YYYY-MM-DD'),
        note: note.trim() || undefined
      })
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <Modal
      open={open}
      onCancel={onCancel}
      width={560}
      title={
        <Flex align='center' gap={8}>
          <AuditOutlined className='text-emerald-500' />
          <span>Tạo phiếu kiểm kê</span>
        </Flex>
      }
      footer={
        <Flex justify='flex-end' gap={8}>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button type='primary' loading={isSubmitting} onClick={handleSubmit}>
            Tạo phiếu
          </Button>
        </Flex>
      }
    >
      <div className='mt-4 flex flex-col gap-4'>
        <Alert
          type='info'
          showIcon
          message='Hệ thống sẽ chốt tồn hiện tại của toàn bộ biến thể trong kho'
          description='Sau khi tạo, bạn nhập số đếm thực tế cho từng biến thể rồi gửi duyệt.'
        />

        <div>
          <Typography.Text className='mb-1.5 block text-xs font-medium text-slate-500'>Kho kiểm kê</Typography.Text>
          <Select<number>
            value={warehouseId}
            onChange={setWarehouseId}
            loading={isWarehouseLoading}
            placeholder='Chọn kho kiểm kê'
            className='w-full'
            options={warehouses.map((warehouse) => ({
              value: warehouse.id,
              label: warehouse.isDefault ? `${warehouse.name} (mặc định)` : warehouse.name
            }))}
          />
        </div>

        <div>
          <Typography.Text className='mb-1.5 block text-xs font-medium text-slate-500'>Ngày kiểm kê</Typography.Text>
          <DatePicker
            className='w-full'
            format='DD/MM/YYYY'
            value={stocktakeDate}
            onChange={(value) => value && setStocktakeDate(value)}
            disabledDate={(current) => current.isAfter(dayjs(), 'day')}
            allowClear={false}
          />
        </div>

        <div>
          <div className='mb-1.5 flex items-center justify-between gap-3'>
            <Typography.Text className='text-xs font-medium text-slate-500'>Ghi chú</Typography.Text>
            <span className='text-xs text-slate-400 tabular-nums'>{note.length}/500</span>
          </div>
          <Input.TextArea
            value={note}
            onChange={(event) => setNote(event.target.value)}
            placeholder='Ví dụ: Kiểm kê định kỳ cuối tháng'
            maxLength={500}
            autoSize={{ minRows: 3, maxRows: 5 }}
          />
        </div>
      </div>
    </Modal>
  )
}

export default StocktakeCreateModal
