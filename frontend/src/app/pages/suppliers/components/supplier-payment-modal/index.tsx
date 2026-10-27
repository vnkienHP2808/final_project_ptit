import { useEffect, useState } from 'react'
import {
  Alert,
  Button,
  DatePicker,
  Flex,
  Input,
  InputNumber,
  Modal,
  Radio,
  Select,
  Spin,
  Table,
  Tag,
  Typography
} from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { DollarOutlined, InfoCircleOutlined } from '@ant-design/icons'
import dayjs, { type Dayjs } from 'dayjs'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import supplierService from '@/shared/services/supplier.service'
import type {
  AllocationMode,
  SupplierDebtDetail,
  SupplierDebtItem,
  SupplierPaymentMethod,
  SupplierRef
} from '@/shared/types/supplier.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatCurrency } from '@/shared/utils/number.util'
import { formatSupplierDate, SUPPLIER_PAYMENT_METHOD_META } from '../../supplier.util'

interface SupplierPaymentModalProps {
  open: boolean
  supplier: SupplierRef | null
  onCancel: () => void
  onSuccess: () => void
}

const SupplierPaymentModal = ({ open, supplier, onCancel, onSuccess }: SupplierPaymentModalProps) => {
  const { showSuccess, showError } = useNotificationHook()

  const [detail, setDetail] = useState<SupplierDebtDetail | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  const [amount, setAmount] = useState<number | null>(null)
  const [paymentMethod, setPaymentMethod] = useState<SupplierPaymentMethod>('CASH')
  const [paymentDate, setPaymentDate] = useState<Dayjs | null>(dayjs())
  const [note, setNote] = useState('')
  const [mode, setMode] = useState<AllocationMode>('FIFO')
  const [allocations, setAllocations] = useState<Record<number, number | null>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const orderItems = detail?.items.filter((item) => Number(item.remainingAmount) > 0) ?? []
  const orderDebt = orderItems.reduce((sum, item) => sum + Number(item.remainingAmount), 0)

  useEffect(() => {
    if (!open) return
    setAmount(null)
    setPaymentMethod('CASH')
    setPaymentDate(dayjs())
    setNote('')
    setMode('FIFO')
    setAllocations({})
    setFormError(null)
    setDetail(null)
    setLoadError(null)
  }, [open, supplier?.id])

  useEffect(() => {
    if (!open || !supplier) return
    let isCancelled = false

    const fetchDetail = async () => {
      setIsLoading(true)
      setLoadError(null)
      try {
        const response = await supplierService.getDebtDetail(supplier.id)
        if (isCancelled) return

        const data = response.data.data
        const remaining = data.items.reduce((sum, item) => sum + Number(item.remainingAmount), 0)
        setDetail(data)
        setAmount(remaining > 0 ? remaining : null)
        setAllocations(
          data.items.reduce<Record<number, number | null>>((result, item) => {
            if (Number(item.remainingAmount) > 0) result[item.id] = null
            return result
          }, {})
        )
      } catch (error) {
        if (!isCancelled) setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchDetail()
    return () => {
      isCancelled = true
    }
  }, [open, supplier, reloadKey])

  const handleModeChange = (nextMode: AllocationMode) => {
    setMode(nextMode)
    setFormError(null)
    if (nextMode === 'FIFO') {
      setAllocations({})
      return
    }
    setAllocations(
      orderItems.reduce<Record<number, number | null>>((result, item) => {
        result[item.id] = null
        return result
      }, {})
    )
  }

  // Điền nhanh theo đúng thứ tự FIFO để người dùng thấy trước khi gửi MANUAL
  const handleFillFifo = () => {
    const target = amount ?? orderDebt
    let remaining = target
    const next: Record<number, number | null> = {}

    orderItems
      .slice()
      .sort((first, second) => first.date.localeCompare(second.date))
      .forEach((item) => {
        if (remaining <= 0) return
        const value = Math.min(remaining, Number(item.remainingAmount))
        next[item.id] = value > 0 ? value : null
        remaining -= value
      })

    setAllocations(next)
    setFormError(remaining > 0 ? 'Số tiền trả vượt quá tổng nợ phiếu nhập còn lại' : null)
  }

  const allocationSum = Object.values(allocations).reduce<number>((sum, value) => sum + Number(value ?? 0), 0)

  const handleSubmit = async () => {
    if (!supplier) return
    setFormError(null)

    if (!amount || amount <= 0) {
      setFormError('Vui lòng nhập số tiền trả lớn hơn 0')
      return
    }
    if (orderDebt <= 0) {
      setFormError('Nhà cung cấp không còn nợ phiếu nhập để thanh toán')
      return
    }
    if (amount > orderDebt) {
      setFormError(`Số tiền trả vượt quá nợ phiếu nhập còn lại (${formatCurrency(orderDebt)})`)
      return
    }

    const manualAllocations = orderItems
      .map((item) => ({ purchaseOrderId: item.id, amount: Number(allocations[item.id] ?? 0) }))
      .filter((item) => item.amount > 0)

    if (mode === 'MANUAL') {
      if (manualAllocations.length === 0) {
        setFormError('Vui lòng phân bổ số tiền cho ít nhất một phiếu nhập')
        return
      }
      const exceededItem = orderItems.find((item) => Number(allocations[item.id] ?? 0) > Number(item.remainingAmount))
      if (exceededItem) {
        setFormError(`Phiếu ${exceededItem.code} vượt quá số tiền còn nợ`)
        return
      }
      if (Math.round(allocationSum * 100) !== Math.round(amount * 100)) {
        setFormError('Tổng tiền phân bổ phải bằng đúng số tiền trả')
        return
      }
    }

    setIsSubmitting(true)
    try {
      const response = await supplierService.createPayment({
        supplierId: supplier.id,
        amount,
        paymentMethod,
        paymentDate: paymentDate ? paymentDate.format('YYYY-MM-DD') : undefined,
        note: note.trim() || undefined,
        mode,
        allocations: mode === 'MANUAL' ? manualAllocations : undefined
      })
      showSuccess(`${response.data.message} · Phiếu chi ${response.data.data.code}`)
      onSuccess()
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setIsSubmitting(false)
    }
  }

  const allocationColumns: ColumnsType<SupplierDebtItem> = [
    {
      title: 'Phiếu nhập',
      dataIndex: 'code',
      key: 'code',
      width: 170,
      render: (code: string, item) => (
        <div>
          <Typography.Text strong className='text-slate-800'>
            {code}
          </Typography.Text>
          <div className='text-xs text-slate-500'>{formatSupplierDate(item.date)}</div>
        </div>
      )
    },
    {
      title: 'Còn nợ',
      dataIndex: 'remainingAmount',
      key: 'remainingAmount',
      width: 140,
      align: 'right',
      render: (remaining: number) => (
        <span className='font-medium text-rose-600'>{formatCurrency(Number(remaining))}</span>
      )
    },
    {
      title: 'Phân bổ',
      key: 'allocation',
      width: 180,
      render: (_, item) => (
        <InputNumber
          value={allocations[item.id] ?? null}
          onChange={(value) => setAllocations((current) => ({ ...current, [item.id]: value }))}
          min={0}
          max={Number(item.remainingAmount)}
          precision={0}
          addonAfter='đ'
          className='!w-full'
          placeholder='0'
        />
      )
    }
  ]

  return (
    <Modal
      open={open}
      onCancel={onCancel}
      width={780}
      maskClosable={!isSubmitting}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-rose-50 text-rose-500'>
            <DollarOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>Trả tiền nhà cung cấp</div>
            <div className='text-xs font-normal text-slate-500'>
              {supplier ? `${supplier.name} · ${supplier.code}` : 'Phân bổ tiền trả vào các phiếu nhập còn nợ'}
            </div>
          </div>
        </Flex>
      }
      footer={
        <Flex justify='flex-end' gap={8}>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button
            type='primary'
            loading={isSubmitting}
            disabled={isLoading || Boolean(loadError) || orderDebt <= 0}
            onClick={handleSubmit}
          >
            Xác nhận trả tiền
          </Button>
        </Flex>
      }
    >
      <div className='mt-4 flex flex-col gap-4'>
        {isLoading ? (
          <Flex justify='center' className='py-10'>
            <Spin />
          </Flex>
        ) : loadError ? (
          <Alert
            type='error'
            showIcon
            message='Không tải được công nợ của nhà cung cấp'
            description={loadError}
            action={
              <Button size='small' onClick={() => setReloadKey((key) => key + 1)}>
                Thử lại
              </Button>
            }
          />
        ) : (
          <>
            <Alert
              type='info'
              showIcon
              icon={<InfoCircleOutlined />}
              message={`Nợ phiếu nhập còn lại: ${formatCurrency(orderDebt)}`}
              description='Khoản trả này chỉ phân bổ vào các phiếu nhập. Muốn trả nợ đầu kỳ, dùng chức năng "Trả nợ đầu kỳ".'
            />

            <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
              <div className='flex flex-col gap-1.5'>
                <span className='text-sm font-medium text-slate-700'>
                  Số tiền trả <span className='text-red-500'>*</span>
                </span>
                <InputNumber
                  value={amount}
                  onChange={(value) => setAmount(value)}
                  min={0}
                  max={orderDebt}
                  precision={0}
                  addonAfter='đ'
                  className='!w-full'
                  placeholder='Nhập số tiền'
                  status={formError && (!amount || amount <= 0) ? 'error' : undefined}
                />
              </div>

              <div className='flex flex-col gap-1.5'>
                <span className='text-sm font-medium text-slate-700'>
                  Hình thức <span className='text-red-500'>*</span>
                </span>
                <Select<SupplierPaymentMethod>
                  value={paymentMethod}
                  onChange={setPaymentMethod}
                  options={(Object.keys(SUPPLIER_PAYMENT_METHOD_META) as SupplierPaymentMethod[]).map((value) => ({
                    value,
                    label: SUPPLIER_PAYMENT_METHOD_META[value]
                  }))}
                />
              </div>

              <div className='flex flex-col gap-1.5'>
                <span className='text-sm font-medium text-slate-700'>Ngày trả</span>
                <DatePicker
                  value={paymentDate}
                  onChange={(value) => setPaymentDate(value)}
                  format='DD/MM/YYYY'
                  className='!w-full'
                  disabledDate={(current) => Boolean(current && current.isAfter(dayjs().endOf('day')))}
                />
              </div>

              <div className='flex flex-col gap-1.5'>
                <span className='text-sm font-medium text-slate-700'>Cách phân bổ</span>
                <Radio.Group
                  value={mode}
                  onChange={(event) => handleModeChange(event.target.value as AllocationMode)}
                  optionType='button'
                  buttonStyle='solid'
                  options={[
                    { label: 'FIFO (cũ nhất trước)', value: 'FIFO' },
                    { label: 'Phân bổ tay', value: 'MANUAL' }
                  ]}
                />
              </div>
            </div>

            <div className='flex flex-col gap-1.5'>
              <div className='flex items-center justify-between gap-2'>
                <span className='text-sm font-medium text-slate-700'>Ghi chú</span>
                <span className='text-xs text-slate-400 tabular-nums'>{note.length}/500</span>
              </div>
              <Input.TextArea
                value={note}
                onChange={(event) => setNote(event.target.value)}
                rows={2}
                maxLength={500}
                placeholder='Ghi chú cho phiếu chi (không bắt buộc)'
              />
            </div>

            {mode === 'MANUAL' && (
              <div className='flex flex-col gap-2'>
                <Flex align='center' justify='space-between' gap={8} wrap>
                  <Flex align='center' gap={8}>
                    <Typography.Text strong>Phân bổ theo phiếu nhập</Typography.Text>
                    <Tag
                      color={
                        Math.round(allocationSum * 100) === Math.round((amount ?? 0) * 100) ? 'success' : 'warning'
                      }
                    >
                      Đã phân bổ {formatCurrency(allocationSum)}
                    </Tag>
                  </Flex>
                  <Button size='small' onClick={handleFillFifo}>
                    Điền theo FIFO
                  </Button>
                </Flex>
                <Table<SupplierDebtItem>
                  rowKey='id'
                  columns={allocationColumns}
                  dataSource={orderItems}
                  pagination={false}
                  size='small'
                  scroll={{ x: 560 }}
                />
              </div>
            )}

            {formError && <Alert type='error' showIcon message={formError} />}
          </>
        )}
      </div>
    </Modal>
  )
}

export default SupplierPaymentModal
