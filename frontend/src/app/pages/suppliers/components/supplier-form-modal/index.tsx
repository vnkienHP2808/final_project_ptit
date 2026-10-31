import { useEffect, useRef, useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { Button, Dialog, Field, Input, Money, MoneyInput, Select, Textarea } from '@/shared/design-system'
import type { CreateSupplierRequest, PaymentTerm, Supplier, UpdateSupplierRequest } from '@/shared/types/supplier.type'
import { PAYMENT_TERM_META } from '../../supplier.util'

interface SupplierFormModalProps {
  open: boolean
  supplier: Supplier | null
  onCancel: () => void
  onSubmit: (payload: CreateSupplierRequest | UpdateSupplierRequest, id?: number) => Promise<boolean>
}

interface SupplierFormValues {
  name: string
  taxCode: string
  phone: string
  email: string
  address: string
  contactPerson: string
  paymentTerm: PaymentTerm
  // null khi ô trống: luật required cũ báo lỗi thay vì ngầm lưu 0
  openingBalance: number | null
}

const EMPTY_FORM: SupplierFormValues = {
  name: '',
  taxCode: '',
  phone: '',
  email: '',
  address: '',
  contactPerson: '',
  paymentTerm: 'COD',
  openingBalance: 0
}

const PAYMENT_TERM_OPTIONS = (Object.keys(PAYMENT_TERM_META) as PaymentTerm[]).map((value) => ({
  value,
  label: `${PAYMENT_TERM_META[value].label} – ${PAYMENT_TERM_META[value].description}`
}))

const toFormValues = (supplier: Supplier | null): SupplierFormValues =>
  supplier
    ? {
        name: supplier.name,
        taxCode: supplier.taxCode,
        phone: supplier.phone,
        email: supplier.email,
        address: supplier.address,
        contactPerson: supplier.contactPerson,
        paymentTerm: supplier.paymentTerm,
        openingBalance: Number(supplier.openingBalance)
      }
    : EMPTY_FORM

const SupplierFormModal = ({ open, supplier, onCancel, onSubmit }: SupplierFormModalProps) => {
  const isEditing = Boolean(supplier)
  // Ô dư nợ đầu kỳ gõ sai: MoneyInput trả null như ô trống, nên giữ câu lỗi riêng để chặn lưu thay vì lưu thành 0
  const [openingError, setOpeningError] = useState<string | null>(null)
  const openingErrorRef = useRef<string | null>(null)
  const {
    control,
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting }
  } = useForm<SupplierFormValues>({ defaultValues: EMPTY_FORM })

  const handleOpeningInvalid = (message: string | null) => {
    openingErrorRef.current = message
    setOpeningError(message)
  }

  useEffect(() => {
    if (!open) return
    reset(toFormValues(supplier))
    handleOpeningInvalid(null)
  }, [open, supplier, reset])

  const handleSave = handleSubmit(async (values) => {
    if (openingErrorRef.current) return

    const common = {
      name: values.name.trim(),
      taxCode: values.taxCode.trim(),
      phone: values.phone.trim(),
      email: values.email.trim(),
      address: values.address.trim(),
      contactPerson: values.contactPerson.trim(),
      paymentTerm: values.paymentTerm
    }

    const payload: CreateSupplierRequest | UpdateSupplierRequest = isEditing
      ? common
      : { ...common, openingBalance: Number(values.openingBalance ?? 0) }

    const isSaved = await onSubmit(payload, supplier?.id)
    if (isSaved) onCancel()
  })

  const hasOpeningError = !isEditing && Boolean(openingError)

  return (
    <Dialog
      open={open}
      size='md'
      icon='shop'
      title={isEditing ? 'Cập nhật nhà cung cấp' : 'Thêm nhà cung cấp mới'}
      description='Mã nhà cung cấp được hệ thống tự sinh theo dạng NCC-#####'
      // Đang lưu thì không cho đóng bằng Esc, nền hay nút X (thay maskClosable của Modal cũ)
      onClose={isSubmitting ? undefined : onCancel}
      footer={
        <>
          <Button variant='secondary' onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button
            variant='primary'
            type='submit'
            form='supplier-form'
            loading={isSubmitting}
            disabled={hasOpeningError}
          >
            {isEditing ? 'Lưu thay đổi' : 'Tạo nhà cung cấp'}
          </Button>
        </>
      }
    >
      <form id='supplier-form' onSubmit={handleSave} noValidate className='flex flex-col gap-4'>
        <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
          <Field label='Tên nhà cung cấp' htmlFor='supplier-name' required error={errors.name?.message}>
            <Input
              id='supplier-name'
              placeholder='Ví dụ: Công ty TNHH Thực phẩm An Phát'
              maxLength={255}
              autoComplete='off'
              data-autofocus
              error={!!errors.name}
              {...register('name', {
                required: 'Vui lòng nhập tên nhà cung cấp',
                maxLength: { value: 255, message: 'Tên tối đa 255 ký tự' },
                validate: (value) => value.trim().length > 0 || 'Vui lòng nhập tên nhà cung cấp'
              })}
            />
          </Field>

          <Field
            label='Mã số thuế'
            htmlFor='supplier-tax-code'
            required
            error={errors.taxCode?.message}
            hint='10 hoặc 13 chữ số.'
          >
            <Input
              id='supplier-tax-code'
              placeholder='0123456789'
              maxLength={13}
              inputMode='numeric'
              autoComplete='off'
              className='sb-mono'
              error={!!errors.taxCode}
              {...register('taxCode', {
                required: 'Vui lòng nhập mã số thuế',
                pattern: { value: /^\d{10}(\d{3})?$/, message: 'Mã số thuế phải là 10 hoặc 13 chữ số' }
              })}
            />
          </Field>

          <Field
            label='Số điện thoại'
            htmlFor='supplier-phone'
            required
            error={errors.phone?.message}
            hint='10 số, bắt đầu bằng 0.'
          >
            <Input
              id='supplier-phone'
              placeholder='0900000000'
              maxLength={10}
              inputMode='tel'
              autoComplete='off'
              error={!!errors.phone}
              {...register('phone', {
                required: 'Vui lòng nhập số điện thoại',
                pattern: { value: /^0\d{9}$/, message: 'Số điện thoại phải gồm 10 số và bắt đầu bằng 0' }
              })}
            />
          </Field>

          <Field label='Email' htmlFor='supplier-email' required error={errors.email?.message}>
            <Input
              id='supplier-email'
              type='email'
              placeholder='nhacungcap@example.com'
              maxLength={100}
              autoComplete='off'
              error={!!errors.email}
              {...register('email', {
                required: 'Vui lòng nhập email',
                maxLength: { value: 100, message: 'Email tối đa 100 ký tự' },
                validate: (value) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim()) || 'Email không đúng định dạng'
              })}
            />
          </Field>

          <Field label='Người liên hệ' htmlFor='supplier-contact' required error={errors.contactPerson?.message}>
            <Input
              id='supplier-contact'
              placeholder='Ví dụ: Trần Thị Bình'
              maxLength={255}
              autoComplete='off'
              error={!!errors.contactPerson}
              {...register('contactPerson', {
                required: 'Vui lòng nhập người liên hệ',
                maxLength: { value: 255, message: 'Người liên hệ tối đa 255 ký tự' }
              })}
            />
          </Field>

          <Field
            label='Điều khoản thanh toán'
            htmlFor='supplier-payment-term'
            required
            error={errors.paymentTerm?.message}
          >
            <Select
              id='supplier-payment-term'
              error={!!errors.paymentTerm}
              options={PAYMENT_TERM_OPTIONS}
              {...register('paymentTerm', { required: 'Vui lòng chọn điều khoản thanh toán' })}
            />
          </Field>
        </div>

        <Field label='Địa chỉ' htmlFor='supplier-address' required error={errors.address?.message}>
          <Textarea
            id='supplier-address'
            rows={2}
            maxLength={500}
            placeholder='Số nhà, đường, phường/xã, quận/huyện, tỉnh/thành phố'
            error={!!errors.address}
            {...register('address', {
              required: 'Vui lòng nhập địa chỉ',
              maxLength: { value: 500, message: 'Địa chỉ tối đa 500 ký tự' }
            })}
          />
        </Field>

        {!isEditing && (
          <Field
            label='Dư nợ đầu kỳ'
            htmlFor='supplier-opening-balance'
            required
            error={openingError ?? errors.openingBalance?.message}
            hint='Số tiền đang nợ nhà cung cấp trước khi dùng hệ thống. Nhập 0 nếu không có.'
          >
            <Controller
              control={control}
              name='openingBalance'
              rules={{
                required: 'Vui lòng nhập dư nợ đầu kỳ',
                min: { value: 0, message: 'Dư nợ đầu kỳ không được nhỏ hơn 0' }
              }}
              render={({ field }) => (
                <MoneyInput
                  id='supplier-opening-balance'
                  ref={field.ref}
                  name={field.name}
                  value={field.value}
                  // Ô trống báo "Vui lòng nhập dư nợ đầu kỳ"; chữ gõ sai bị chặn qua onInvalidChange
                  onChange={field.onChange}
                  onInvalidChange={handleOpeningInvalid}
                  onBlur={field.onBlur}
                  error={!!errors.openingBalance || Boolean(openingError)}
                />
              )}
            />
          </Field>
        )}

        {isEditing && (
          <div className='rounded-card border-border-default bg-surface-subtle text-text-secondary border border-dashed px-3 py-2.5 text-xs'>
            Dư nợ đầu kỳ hiện tại:{' '}
            <Money value={Number(supplier?.openingBalance ?? 0)} strong className='text-text-strong' />. Dư nợ đầu kỳ
            chỉ được giảm qua chức năng trả nợ đầu kỳ.
          </div>
        )}
      </form>
    </Dialog>
  )
}

export default SupplierFormModal
