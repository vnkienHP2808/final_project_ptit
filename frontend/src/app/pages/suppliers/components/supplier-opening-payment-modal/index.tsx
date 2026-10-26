import { useEffect, useState } from 'react'
import { Alert, Button, DatePicker, Flex, Input, InputNumber, Modal, Select, Spin, Typography } from 'antd'
import { DollarOutlined, InfoCircleOutlined } from '@ant-design/icons'
import dayjs, { type Dayjs } from 'dayjs'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import supplierService from '@/shared/services/supplier.service'
import type { SupplierDebtDetail, SupplierPaymentMethod, SupplierRef } from '@/shared/types/supplier.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatCurrency } from '@/shared/utils/number.util'
import { SUPPLIER_PAYMENT_METHOD_META } from '../../supplier.util'

interface SupplierOpeningPaymentModalProps {
  open: boolean
  supplier: SupplierRef | null
  onCancel: () => void
  onSuccess: () => void
}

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

  const handleSubmit = async () => {
    if (!supplier) return
    setFormError(null)

    if (!amount || amount <= 0) {
      setFormError('Vui lòng nhập số tiền trả lớn hơn 0')
      return
    }
    if (openingBalance <= 0) {
      setFormError('Nhà cung cấp không còn nợ đầu kỳ để thanh toán')
      return
    }
    if (amount > openingBalance) {
      setFormError(`Số tiền trả vượt quá nợ đầu kỳ còn lại (${formatCurrency(openingBalance)})`)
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
      showSuccess(`${response.data.message} · Còn nợ đầu kỳ ${formatCurrency(Number(result.remainingOpeningBalance))}`)
      onSuccess()
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <Modal
      open={open}
      onCancel={onCancel}
      width={560}
      maskClosable={!isSubmitting}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-purple-50 text-purple-600'>
            <DollarOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>Trả nợ đầu kỳ</div>
            <div className='text-xs font-normal text-slate-500'>
              {supplier ? `${supplier.name} · ${supplier.code}` : 'Giảm trực tiếp dư nợ đầu kỳ của nhà cung cấp'}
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
            disabled={isLoading || Boolean(loadError) || openingBalance <= 0}
            onClick={handleSubmit}
          >
            Xác nhận trả nợ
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
              message={`Nợ đầu kỳ còn lại: ${formatCurrency(openingBalance)}`}
              description='Khoản trả này làm giảm trực tiếp dư nợ đầu kỳ, không phân bổ vào phiếu nhập.'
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
                  max={openingBalance}
                  precision={0}
                  addonAfter='đ'
                  className='!w-full'
                  placeholder='Nhập số tiền'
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

            <Typography.Text className='text-xs text-slate-400'>
              Sau khi trả, hệ thống tự sinh phiếu chi loại OPENING và cập nhật lại công nợ.
            </Typography.Text>

            {formError && <Alert type='error' showIcon message={formError} />}
          </>
        )}
      </div>
    </Modal>
  )
}

export default SupplierOpeningPaymentModal
