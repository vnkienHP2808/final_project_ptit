import { useEffect } from 'react'
import { Button, Flex, Input, InputNumber, Modal, Select } from 'antd'
import { ShopOutlined } from '@ant-design/icons'
import { Controller, useForm } from 'react-hook-form'
import FormField from '@/shared/components/form-field'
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
  openingBalance: number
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
  const {
    control,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting }
  } = useForm<SupplierFormValues>({ defaultValues: EMPTY_FORM })

  useEffect(() => {
    if (open) reset(toFormValues(supplier))
  }, [open, supplier, reset])

  const handleSave = handleSubmit(async (values) => {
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
      : { ...common, openingBalance: Number(values.openingBalance) }

    const isSaved = await onSubmit(payload, supplier?.id)
    if (isSaved) onCancel()
  })

  return (
    <Modal
      open={open}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-emerald-50 text-emerald-600'>
            <ShopOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>
              {isEditing ? 'Cập nhật nhà cung cấp' : 'Thêm nhà cung cấp mới'}
            </div>
            <div className='text-xs font-normal text-slate-500'>
              Mã nhà cung cấp được hệ thống tự sinh theo dạng NCC-#####
            </div>
          </div>
        </Flex>
      }
      onCancel={onCancel}
      width={680}
      maskClosable={!isSubmitting}
      footer={
        <Flex justify='flex-end' gap={8}>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button type='primary' loading={isSubmitting} onClick={handleSave}>
            {isEditing ? 'Lưu thay đổi' : 'Tạo nhà cung cấp'}
          </Button>
        </Flex>
      }
    >
      <form onSubmit={handleSave} noValidate className='mt-4 flex flex-col gap-4'>
        <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
          <FormField label='Tên nhà cung cấp' required error={errors.name?.message}>
            <Controller
              control={control}
              name='name'
              rules={{
                required: 'Vui lòng nhập tên nhà cung cấp',
                maxLength: { value: 255, message: 'Tên tối đa 255 ký tự' },
                validate: (value) => value.trim().length > 0 || 'Vui lòng nhập tên nhà cung cấp'
              }}
              render={({ field }) => (
                <Input
                  {...field}
                  placeholder='Ví dụ: Công ty TNHH Thực phẩm An Phát'
                  maxLength={255}
                  status={errors.name ? 'error' : undefined}
                />
              )}
            />
          </FormField>

          <FormField label='Mã số thuế' required error={errors.taxCode?.message} hint='10 hoặc 13 chữ số.'>
            <Controller
              control={control}
              name='taxCode'
              rules={{
                required: 'Vui lòng nhập mã số thuế',
                pattern: { value: /^\d{10}(\d{3})?$/, message: 'Mã số thuế phải là 10 hoặc 13 chữ số' }
              }}
              render={({ field }) => (
                <Input
                  {...field}
                  placeholder='0123456789'
                  maxLength={13}
                  status={errors.taxCode ? 'error' : undefined}
                />
              )}
            />
          </FormField>

          <FormField label='Số điện thoại' required error={errors.phone?.message} hint='10 số, bắt đầu bằng 0.'>
            <Controller
              control={control}
              name='phone'
              rules={{
                required: 'Vui lòng nhập số điện thoại',
                pattern: { value: /^0\d{9}$/, message: 'Số điện thoại phải gồm 10 số và bắt đầu bằng 0' }
              }}
              render={({ field }) => (
                <Input {...field} placeholder='0900000000' maxLength={10} status={errors.phone ? 'error' : undefined} />
              )}
            />
          </FormField>

          <FormField label='Email' required error={errors.email?.message}>
            <Controller
              control={control}
              name='email'
              rules={{
                required: 'Vui lòng nhập email',
                maxLength: { value: 100, message: 'Email tối đa 100 ký tự' },
                validate: (value) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim()) || 'Email không đúng định dạng'
              }}
              render={({ field }) => (
                <Input
                  {...field}
                  placeholder='nhacungcap@example.com'
                  maxLength={100}
                  status={errors.email ? 'error' : undefined}
                />
              )}
            />
          </FormField>

          <FormField label='Người liên hệ' required error={errors.contactPerson?.message}>
            <Controller
              control={control}
              name='contactPerson'
              rules={{
                required: 'Vui lòng nhập người liên hệ',
                maxLength: { value: 255, message: 'Người liên hệ tối đa 255 ký tự' }
              }}
              render={({ field }) => (
                <Input
                  {...field}
                  placeholder='Ví dụ: Trần Thị Bình'
                  maxLength={255}
                  status={errors.contactPerson ? 'error' : undefined}
                />
              )}
            />
          </FormField>

          <FormField label='Điều khoản thanh toán' required error={errors.paymentTerm?.message}>
            <Controller
              control={control}
              name='paymentTerm'
              rules={{ required: 'Vui lòng chọn điều khoản thanh toán' }}
              render={({ field }) => (
                <Select<PaymentTerm>
                  value={field.value}
                  onChange={field.onChange}
                  options={(Object.keys(PAYMENT_TERM_META) as PaymentTerm[]).map((value) => ({
                    value,
                    label: `${PAYMENT_TERM_META[value].label} – ${PAYMENT_TERM_META[value].description}`
                  }))}
                />
              )}
            />
          </FormField>
        </div>

        <FormField label='Địa chỉ' required error={errors.address?.message}>
          <Controller
            control={control}
            name='address'
            rules={{
              required: 'Vui lòng nhập địa chỉ',
              maxLength: { value: 500, message: 'Địa chỉ tối đa 500 ký tự' }
            }}
            render={({ field }) => (
              <Input.TextArea
                {...field}
                rows={2}
                maxLength={500}
                placeholder='Số nhà, đường, phường/xã, quận/huyện, tỉnh/thành phố'
                status={errors.address ? 'error' : undefined}
              />
            )}
          />
        </FormField>

        {!isEditing && (
          <FormField
            label='Dư nợ đầu kỳ'
            required
            error={errors.openingBalance?.message}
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
                <InputNumber
                  value={field.value}
                  onChange={(value) => field.onChange(value ?? 0)}
                  min={0}
                  precision={0}
                  addonAfter='đ'
                  className='!w-full'
                  status={errors.openingBalance ? 'error' : undefined}
                />
              )}
            />
          </FormField>
        )}

        {isEditing && (
          <div className='rounded-xl border border-dashed border-slate-200 bg-slate-50/70 px-3 py-2.5 text-xs text-slate-500'>
            Dư nợ đầu kỳ hiện tại:{' '}
            <strong className='text-slate-700'>{supplier?.openingBalance.toLocaleString('vi-VN')} đ</strong>. Dư nợ đầu
            kỳ chỉ được giảm qua chức năng trả nợ đầu kỳ.
          </div>
        )}
      </form>
    </Modal>
  )
}

export default SupplierFormModal
