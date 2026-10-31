import { useEffect, useRef, useState } from 'react'
import dayjs, { type Dayjs } from 'dayjs'
import {
  Alert,
  Button,
  DataTable,
  DatePicker,
  DateText,
  Dialog,
  Field,
  Icon,
  Money,
  MoneyInput,
  SegmentedControl,
  Select,
  StateView,
  Tag,
  Textarea,
  formatMoney,
  type DataColumn
} from '@/shared/design-system'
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
import { SUPPLIER_PAYMENT_METHOD_META } from '../../supplier.util'

interface SupplierPaymentModalProps {
  open: boolean
  supplier: SupplierRef | null
  onCancel: () => void
  onSuccess: () => void
}

const PAYMENT_METHOD_OPTIONS = (Object.keys(SUPPLIER_PAYMENT_METHOD_META) as SupplierPaymentMethod[]).map((value) => ({
  value,
  label: SUPPLIER_PAYMENT_METHOD_META[value]
}))

const MODE_OPTIONS: { value: AllocationMode; label: string }[] = [
  { value: 'FIFO', label: 'FIFO (cũ nhất trước)' },
  { value: 'MANUAL', label: 'Phân bổ tay' }
]

const INVALID_DATE_MESSAGE = 'Ngày trả không hợp lệ'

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

  // Ô tiền và ô ngày trả null cho cả ô trống lẫn chữ gõ sai: giữ câu lỗi riêng để chặn gửi thay vì gửi sai
  const [amountError, setAmountError] = useState<string | null>(null)
  const [allocationErrors, setAllocationErrors] = useState<Record<number, string>>({})
  const [dateError, setDateError] = useState<string | null>(null)
  const dateFieldRef = useRef<HTMLDivElement>(null)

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
    setAmountError(null)
    setAllocationErrors({})
    setDateError(null)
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
    // Bảng phân bổ đóng/mở lại thì các ô cũ không còn, bỏ luôn lỗi gõ sai của chúng
    setAllocationErrors({})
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

  const setAllocationError = (itemId: number, message: string | null) => {
    setAllocationErrors((current) => {
      if ((current[itemId] ?? null) === message) return current
      const next = { ...current }
      if (message === null) delete next[itemId]
      else next[itemId] = message
      return next
    })
  }

  // Ô ngày đã có chữ mà vẫn ra null nghĩa là gõ sai hoặc chọn ngày sau hôm nay
  const hasTypedDate = () => Boolean(dateFieldRef.current?.querySelector('input')?.value.trim())

  const handleDateChange = (value: Dayjs | null) => {
    setPaymentDate(value)
    setDateError(value === null && hasTypedDate() ? INVALID_DATE_MESSAGE : null)
  }

  const allocationSum = Object.values(allocations).reduce<number>((sum, value) => sum + Number(value ?? 0), 0)
  const isAllocationMatched = Math.round(allocationSum * 100) === Math.round((amount ?? 0) * 100)
  const allocationErrorItems = mode === 'MANUAL' ? orderItems.filter((item) => allocationErrors[item.id]) : []
  const hasInputError = Boolean(amountError) || Boolean(dateError) || allocationErrorItems.length > 0

  const handleSubmit = async () => {
    if (!supplier || hasInputError) return
    setFormError(null)

    if (paymentDate === null && hasTypedDate()) {
      setDateError(INVALID_DATE_MESSAGE)
      return
    }
    if (!amount || amount <= 0) {
      setFormError('Vui lòng nhập số tiền trả lớn hơn 0')
      return
    }
    if (orderDebt <= 0) {
      setFormError('Nhà cung cấp không còn nợ phiếu nhập để thanh toán')
      return
    }
    if (amount > orderDebt) {
      setFormError(`Số tiền trả vượt quá nợ phiếu nhập còn lại (${formatMoney(orderDebt)})`)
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

  const allocationColumns: DataColumn<SupplierDebtItem>[] = [
    {
      key: 'code',
      title: 'Phiếu nhập',
      width: 170,
      render: (item) => (
        <div>
          <div className='sb-mono text-text-strong font-medium'>{item.code}</div>
          <DateText value={item.date} className='text-text-muted text-xs' />
        </div>
      )
    },
    {
      key: 'remainingAmount',
      title: 'Còn nợ',
      width: 140,
      align: 'num',
      render: (item) => <Money value={Number(item.remainingAmount)} tone='negative' strong />
    },
    {
      key: 'allocation',
      title: 'Phân bổ',
      width: 180,
      render: (item) => (
        // Không đặt max: phân bổ quá số còn nợ được chặn khi gửi bằng câu lỗi cũ "Phiếu … vượt quá số tiền còn nợ"
        <MoneyInput
          aria-label={`Phân bổ cho ${item.code}`}
          size='sm'
          value={allocations[item.id] ?? null}
          onChange={(value) => setAllocations((current) => ({ ...current, [item.id]: value }))}
          onInvalidChange={(message) => setAllocationError(item.id, message)}
          placeholder='0'
        />
      )
    }
  ]

  return (
    <Dialog
      open={open}
      size='lg'
      icon='dollar'
      title='Trả tiền nhà cung cấp'
      description={supplier ? `${supplier.name} · ${supplier.code}` : 'Phân bổ tiền trả vào các phiếu nhập còn nợ'}
      // Đang gửi thì không cho đóng bằng Esc, nền hay nút X (thay maskClosable của Modal cũ)
      onClose={isSubmitting ? undefined : onCancel}
      footer={
        <>
          <Button variant='secondary' onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button
            variant='primary'
            loading={isSubmitting}
            disabled={isLoading || Boolean(loadError) || orderDebt <= 0 || hasInputError}
            onClick={handleSubmit}
          >
            Xác nhận trả tiền
          </Button>
        </>
      }
    >
      <div className='flex flex-col gap-4'>
        {isLoading ? (
          <StateView compact kind='loading' />
        ) : loadError ? (
          <Alert
            tone='danger'
            title='Không tải được công nợ của nhà cung cấp'
            actions={
              <Button size='sm' icon='reload' onClick={() => setReloadKey((key) => key + 1)}>
                Thử lại
              </Button>
            }
          >
            {loadError}
          </Alert>
        ) : (
          <>
            <Alert tone='info' title={`Nợ phiếu nhập còn lại: ${formatMoney(orderDebt)}`}>
              Khoản trả này chỉ phân bổ vào các phiếu nhập. Muốn trả nợ đầu kỳ, dùng chức năng "Trả nợ đầu kỳ".
            </Alert>

            <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
              <Field label='Số tiền trả' htmlFor='supplier-payment-amount' required error={amountError}>
                {/* Không đặt max: vượt nợ phiếu nhập được chặn khi gửi bằng câu lỗi cũ có kèm số nợ */}
                <MoneyInput
                  id='supplier-payment-amount'
                  value={amount}
                  onChange={setAmount}
                  onInvalidChange={setAmountError}
                  placeholder='Nhập số tiền'
                  error={Boolean(formError) && (!amount || amount <= 0)}
                />
              </Field>

              <Field label='Hình thức' htmlFor='supplier-payment-method' required>
                <Select
                  id='supplier-payment-method'
                  value={paymentMethod}
                  onChange={(event) => setPaymentMethod(event.target.value as SupplierPaymentMethod)}
                  options={PAYMENT_METHOD_OPTIONS}
                />
              </Field>

              <Field label='Ngày trả' htmlFor='supplier-payment-date' error={dateError}>
                <div ref={dateFieldRef}>
                  <DatePicker
                    id='supplier-payment-date'
                    value={paymentDate}
                    onChange={handleDateChange}
                    maxDate={dayjs()}
                    error={Boolean(dateError)}
                  />
                </div>
              </Field>

              <Field label='Cách phân bổ'>
                <SegmentedControl
                  ariaLabel='Cách phân bổ'
                  value={mode}
                  onChange={(value) => handleModeChange(value as AllocationMode)}
                  options={MODE_OPTIONS}
                />
              </Field>
            </div>

            <Field label='Ghi chú' htmlFor='supplier-payment-note' hint={`${note.length}/500`}>
              <Textarea
                id='supplier-payment-note'
                value={note}
                onChange={(event) => setNote(event.target.value)}
                rows={2}
                maxLength={500}
                placeholder='Ghi chú cho phiếu chi (không bắt buộc)'
              />
            </Field>

            {mode === 'MANUAL' && (
              <div className='flex flex-col gap-2'>
                <div className='flex flex-wrap items-center justify-between gap-2'>
                  <div className='flex items-center gap-2'>
                    <span className='text-text-strong font-semibold'>Phân bổ theo phiếu nhập</span>
                    <Tag tone={isAllocationMatched ? 'success' : 'warning'}>
                      {`Đã phân bổ ${formatMoney(allocationSum)}`}
                    </Tag>
                  </div>
                  <Button size='sm' onClick={handleFillFifo}>
                    Điền theo FIFO
                  </Button>
                </div>
                <div className='rounded-card border-border-subtle overflow-hidden border'>
                  <DataTable<SupplierDebtItem>
                    rowKey='id'
                    columns={allocationColumns}
                    rows={orderItems}
                    compact
                    stickyHeader={false}
                    empty={<StateView compact kind='empty' title='Không có phiếu nhập nào còn nợ' />}
                  />
                  {allocationErrorItems.length > 0 && (
                    <div className='border-border-subtle flex flex-col gap-1 border-t px-[18px] py-2' role='alert'>
                      {allocationErrorItems.map((item) => (
                        <span key={item.id} className='sb-field__error'>
                          <Icon name='exclamation-circle' size={12} />
                          {`Phân bổ phiếu ${item.code}: ${allocationErrors[item.id]}`}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}

            {formError && <Alert tone='danger' title={formError} />}
          </>
        )}
      </div>
    </Dialog>
  )
}

export default SupplierPaymentModal
