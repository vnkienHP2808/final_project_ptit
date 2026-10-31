import { useEffect, useRef, useState } from 'react'
import dayjs, { type Dayjs } from 'dayjs'
import {
  Alert,
  Button,
  DatePicker,
  Dialog,
  Field,
  MoneyInput,
  Select,
  StateView,
  Textarea,
  formatMoney
} from '@/shared/design-system'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import supplierService from '@/shared/services/supplier.service'
import type { SupplierDebtDetail, SupplierPaymentMethod, SupplierRef } from '@/shared/types/supplier.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { SUPPLIER_PAYMENT_METHOD_META } from '../../supplier.util'

interface SupplierOpeningPaymentModalProps {
  open: boolean
  supplier: SupplierRef | null
  onCancel: () => void
  onSuccess: () => void
}

const PAYMENT_METHOD_OPTIONS = (Object.keys(SUPPLIER_PAYMENT_METHOD_META) as SupplierPaymentMethod[]).map((value) => ({
  value,
  label: SUPPLIER_PAYMENT_METHOD_META[value]
}))

const INVALID_DATE_MESSAGE = 'Ngày trả không hợp lệ'

const SupplierOpeningPaymentModal = ({ open, supplier, onCancel, onSuccess }: SupplierOpeningPaymentModalProps) => {
  const { showSuccess, showError } = useNotificationHook()

  const [detail, setDetail] = useState<SupplierDebtDetail | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  const [amount, setAmount] = useState<number | null>(null)
  const [paymentMethod, setPaymentMethod] = useState<SupplierPaymentMethod>('CASH')
  const [paymentDate, setPaymentDate] = useState<Dayjs | null>(dayjs())
  const [note, setNote] = useState('')
  const [formError, setFormError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  // Ô tiền và ô ngày trả null cho cả ô trống lẫn chữ gõ sai: giữ câu lỗi riêng để chặn gửi thay vì gửi sai
  const [amountError, setAmountError] = useState<string | null>(null)
  const [dateError, setDateError] = useState<string | null>(null)
  const dateFieldRef = useRef<HTMLDivElement>(null)

  const openingBalance = Number(detail?.openingBalance ?? 0)

  useEffect(() => {
    if (!open) return
    setAmount(null)
    setPaymentMethod('CASH')
    setPaymentDate(dayjs())
    setNote('')
    setFormError(null)
    setDetail(null)
    setLoadError(null)
    setAmountError(null)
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
        setDetail(response.data.data)
        const opening = Number(response.data.data.openingBalance)
        setAmount(opening > 0 ? opening : null)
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

  // Ô ngày đã có chữ mà vẫn ra null nghĩa là gõ sai hoặc chọn ngày sau hôm nay
  const hasTypedDate = () => Boolean(dateFieldRef.current?.querySelector('input')?.value.trim())

  const handleDateChange = (value: Dayjs | null) => {
    setPaymentDate(value)
    setDateError(value === null && hasTypedDate() ? INVALID_DATE_MESSAGE : null)
  }

  const hasInputError = Boolean(amountError) || Boolean(dateError)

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
    if (openingBalance <= 0) {
      setFormError('Nhà cung cấp không còn nợ đầu kỳ để thanh toán')
      return
    }
    if (amount > openingBalance) {
      setFormError(`Số tiền trả vượt quá nợ đầu kỳ còn lại (${formatMoney(openingBalance)})`)
      return
    }

    setIsSubmitting(true)
    try {
      const response = await supplierService.payOpeningBalance(supplier.id, {
        amount,
        paymentMethod,
        paymentDate: paymentDate ? paymentDate.format('YYYY-MM-DD') : undefined,
        note: note.trim() || undefined
      })
      const result = response.data.data
      showSuccess(`${response.data.message} · Còn nợ đầu kỳ ${formatMoney(Number(result.remainingOpeningBalance))}`)
      onSuccess()
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <Dialog
      open={open}
      size='md'
      icon='dollar'
      title='Trả nợ đầu kỳ'
      description={supplier ? `${supplier.name} · ${supplier.code}` : 'Giảm trực tiếp dư nợ đầu kỳ của nhà cung cấp'}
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
            disabled={isLoading || Boolean(loadError) || openingBalance <= 0 || hasInputError}
            onClick={handleSubmit}
          >
            Xác nhận trả nợ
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
            <Alert tone='info' title={`Nợ đầu kỳ còn lại: ${formatMoney(openingBalance)}`}>
              Khoản trả này làm giảm trực tiếp dư nợ đầu kỳ, không phân bổ vào phiếu nhập.
            </Alert>

            <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
              <Field label='Số tiền trả' htmlFor='supplier-opening-amount' required error={amountError}>
                {/* Không đặt max: vượt nợ đầu kỳ được chặn khi gửi bằng câu lỗi cũ có kèm số nợ */}
                <MoneyInput
                  id='supplier-opening-amount'
                  value={amount}
                  onChange={setAmount}
                  onInvalidChange={setAmountError}
                  placeholder='Nhập số tiền'
                />
              </Field>

              <Field label='Hình thức' htmlFor='supplier-opening-method' required>
                <Select
                  id='supplier-opening-method'
                  value={paymentMethod}
                  onChange={(event) => setPaymentMethod(event.target.value as SupplierPaymentMethod)}
                  options={PAYMENT_METHOD_OPTIONS}
                />
              </Field>
            </div>

            <Field label='Ngày trả' htmlFor='supplier-opening-date' error={dateError}>
              <div ref={dateFieldRef}>
                <DatePicker
                  id='supplier-opening-date'
                  value={paymentDate}
                  onChange={handleDateChange}
                  maxDate={dayjs()}
                  error={Boolean(dateError)}
                />
              </div>
            </Field>

            <Field label='Ghi chú' htmlFor='supplier-opening-note' hint={`${note.length}/500`}>
              <Textarea
                id='supplier-opening-note'
                value={note}
                onChange={(event) => setNote(event.target.value)}
                rows={2}
                maxLength={500}
                placeholder='Ghi chú cho phiếu chi (không bắt buộc)'
              />
            </Field>

            <p className='text-text-muted text-xs'>
              Sau khi trả, hệ thống tự sinh phiếu chi loại OPENING và cập nhật lại công nợ.
            </p>

            {formError && <Alert tone='danger' title={formError} />}
          </>
        )}
      </div>
    </Dialog>
  )
}

export default SupplierOpeningPaymentModal
