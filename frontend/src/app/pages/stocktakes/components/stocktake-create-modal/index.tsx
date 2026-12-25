import { useEffect, useState } from 'react'
import dayjs, { type Dayjs } from 'dayjs'
import { Alert, Button, DatePicker, Dialog, Field, Select, Textarea } from '@/shared/design-system'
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

const NOTE_MAX_LENGTH = 500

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
  // null khi ô ngày trống, gõ sai hoặc là ngày tương lai: chặn tạo phiếu thay vì gửi ngày cũ
  const [stocktakeDate, setStocktakeDate] = useState<Dayjs | null>(dayjs())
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
    if (!stocktakeDate) {
      showError('Vui lòng chọn ngày kiểm kê hợp lệ')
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
    <Dialog
      open={open}
      onClose={onCancel}
      size='md'
      icon='audit'
      title='Tạo phiếu kiểm kê'
      footer={
        <>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button variant='primary' loading={isSubmitting} onClick={() => void handleSubmit()}>
            Tạo phiếu
          </Button>
        </>
      }
    >
      <div className='flex flex-col gap-4'>
        <Alert tone='info' title='Hệ thống sẽ chốt tồn hiện tại của toàn bộ biến thể trong kho'>
          Sau khi tạo, bạn nhập số đếm thực tế cho từng biến thể rồi gửi duyệt.
        </Alert>

        <Field label='Kho kiểm kê' htmlFor='stocktake-create-warehouse'>
          <Select
            id='stocktake-create-warehouse'
            value={warehouseId ?? ''}
            onChange={(event) => setWarehouseId(event.target.value ? Number(event.target.value) : undefined)}
            placeholder={isWarehouseLoading ? 'Đang tải danh sách kho…' : 'Chọn kho kiểm kê'}
            options={warehouses.map((warehouse) => ({
              value: warehouse.id,
              label: warehouse.isDefault ? `${warehouse.name} (mặc định)` : warehouse.name
            }))}
          />
        </Field>

        <Field label='Ngày kiểm kê' htmlFor='stocktake-create-date'>
          <DatePicker
            id='stocktake-create-date'
            value={stocktakeDate}
            onChange={setStocktakeDate}
            maxDate={dayjs().endOf('day')}
          />
        </Field>

        <Field label='Ghi chú' htmlFor='stocktake-create-note' hint={`${note.length}/${NOTE_MAX_LENGTH}`}>
          <Textarea
            id='stocktake-create-note'
            value={note}
            onChange={(event) => setNote(event.target.value)}
            placeholder='Ví dụ: Kiểm kê định kỳ cuối tháng'
            maxLength={NOTE_MAX_LENGTH}
            rows={3}
          />
        </Field>
      </div>
    </Dialog>
  )
}

export default StocktakeCreateModal
