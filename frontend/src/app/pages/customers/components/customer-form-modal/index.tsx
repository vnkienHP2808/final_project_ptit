import { useEffect, useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { Button, Dialog, Field, Input, Select, Textarea } from '@/shared/design-system'
import customerService from '@/shared/services/customer.service'
import type {
  CreateCustomerRequest,
  Customer,
  CustomerGroup,
  CustomerGroupPolicy,
  UpdateCustomerRequest
} from '@/shared/types/customer.type'
import { CUSTOMER_GROUP_META, formatDiscountRate } from '../../customer.util'

interface CustomerFormModalProps {
  open: boolean
  customer: Customer | null
  onCancel: () => void
  onSubmit: (payload: CreateCustomerRequest | UpdateCustomerRequest, id?: number) => Promise<boolean>
}

interface CustomerFormValues {
  name: string
  phone: string
  email: string
  address: string
  customerGroup: CustomerGroup
  note: string
}

const EMPTY_FORM: CustomerFormValues = {
  name: '',
  phone: '',
  email: '',
  address: '',
  customerGroup: 'RETAIL',
  note: ''
}

const toFormValues = (customer: Customer | null): CustomerFormValues =>
  customer
    ? {
        name: customer.name,
        phone: customer.phone ?? '',
        email: customer.email ?? '',
        address: customer.address ?? '',
        customerGroup: customer.customerGroup,
        note: ''
      }
    : EMPTY_FORM

const CustomerFormModal = ({ open, customer, onCancel, onSubmit }: CustomerFormModalProps) => {
  const isEditing = Boolean(customer)
  const [groupPolicies, setGroupPolicies] = useState<CustomerGroupPolicy[]>([])
  const [isLoadingPolicies, setIsLoadingPolicies] = useState(false)
  const {
    control,
    register,
    handleSubmit,
    reset,
    watch,
    formState: { errors, isSubmitting }
  } = useForm<CustomerFormValues>({ defaultValues: EMPTY_FORM })

  const selectedGroup = watch('customerGroup')
  const selectedPolicy = groupPolicies.find((policy) => policy.customerGroup === selectedGroup)
  const groupOptions = (
    groupPolicies.length > 0
      ? groupPolicies.map((policy) => policy.customerGroup)
      : (Object.keys(CUSTOMER_GROUP_META) as CustomerGroup[])
  ).map((value) => ({
    value,
    label: CUSTOMER_GROUP_META[value].label
  }))

  useEffect(() => {
    if (open) reset(toFormValues(customer))
  }, [open, customer, reset])

  useEffect(() => {
    if (!open) return
    let isCancelled = false

    setIsLoadingPolicies(true)
    customerService
      .getGroupPolicies()
      .then((response) => {
        if (!isCancelled) setGroupPolicies(response.data.data)
      })
      .catch(() => {
        if (!isCancelled) setGroupPolicies([])
      })
      .finally(() => {
        if (!isCancelled) setIsLoadingPolicies(false)
      })

    return () => {
      isCancelled = true
    }
  }, [open])

  const handleSave = handleSubmit(async (values) => {
    const common = {
      name: values.name.trim(),
      phone: values.phone.trim() || undefined,
      email: values.email.trim() || undefined,
      address: values.address.trim() || undefined,
      customerGroup: values.customerGroup
    }

    const payload: CreateCustomerRequest | UpdateCustomerRequest = {
      ...common,
      note: values.note.trim() || undefined
    }

    const isSaved = await onSubmit(payload, customer?.id)
    if (isSaved) onCancel()
  })

  return (
    <Dialog
      open={open}
      size='md'
      icon='contacts'
      title={isEditing ? 'Cập nhật khách hàng' : 'Thêm khách hàng mới'}
      description='Mã khách hàng được hệ thống tự sinh theo dạng KH-#####'
      // Đang lưu thì không cho đóng bằng Esc, nền hay nút X (thay maskClosable của Modal cũ)
      onClose={isSubmitting ? undefined : onCancel}
      footer={
        <>
          <Button variant='secondary' onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button variant='primary' type='submit' form='customer-form' loading={isSubmitting}>
            {isEditing ? 'Lưu thay đổi' : 'Tạo khách hàng'}
          </Button>
        </>
      }
    >
      <form id='customer-form' onSubmit={handleSave} noValidate className='flex flex-col gap-4'>
        <Field
          label='Tên khách hàng'
          htmlFor='customer-name'
          required
          error={errors.name?.message}
          hint='Tối đa 255 ký tự.'
        >
          <Input
            id='customer-name'
            placeholder='Ví dụ: Nguyễn Văn An'
            maxLength={255}
            autoComplete='off'
            data-autofocus
            error={!!errors.name}
            {...register('name', {
              required: 'Vui lòng nhập tên khách hàng',
              maxLength: { value: 255, message: 'Tên khách hàng tối đa 255 ký tự' },
              validate: (value) => value.trim().length > 0 || 'Vui lòng nhập tên khách hàng'
            })}
          />
        </Field>

        <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
          <Field
            label='Số điện thoại'
            htmlFor='customer-phone'
            error={errors.phone?.message}
            hint='10 số, bắt đầu bằng 0. Có thể để trống.'
          >
            <Input
              id='customer-phone'
              placeholder='0900000000'
              maxLength={10}
              inputMode='tel'
              autoComplete='off'
              error={!!errors.phone}
              {...register('phone', {
                validate: (value) =>
                  !value.trim() || /^0\d{9}$/.test(value.trim()) || 'Số điện thoại phải gồm 10 số và bắt đầu bằng 0'
              })}
            />
          </Field>

          <Field
            label='Nhóm khách hàng'
            htmlFor='customer-group-select'
            error={errors.customerGroup?.message}
            hint={
              selectedPolicy
                ? `Chiết khấu mặc định ${formatDiscountRate(selectedPolicy.defaultDiscountRate)}; tối đa ${
                    selectedPolicy.maxDiscountRate == null
                      ? 'không giới hạn'
                      : formatDiscountRate(selectedPolicy.maxDiscountRate)
                  }.`
                : undefined
            }
          >
            {/* Select có điều khiển để giữ đúng nhóm đang chọn khi danh sách chính sách tải xong */}
            <Controller
              control={control}
              name='customerGroup'
              rules={{ required: 'Vui lòng chọn nhóm khách hàng' }}
              render={({ field }) => (
                <Select
                  id='customer-group-select'
                  ref={field.ref}
                  name={field.name}
                  value={field.value}
                  onChange={(event) => field.onChange(event.target.value as CustomerGroup)}
                  onBlur={field.onBlur}
                  aria-busy={isLoadingPolicies || undefined}
                  error={!!errors.customerGroup}
                  options={groupOptions}
                />
              )}
            />
          </Field>
        </div>

        <Field label='Email' htmlFor='customer-email' error={errors.email?.message} hint='Tối đa 100 ký tự.'>
          <Input
            id='customer-email'
            type='email'
            placeholder='khachhang@example.com'
            maxLength={100}
            autoComplete='off'
            error={!!errors.email}
            {...register('email', {
              maxLength: { value: 100, message: 'Email tối đa 100 ký tự' },
              validate: (value) =>
                !value.trim() || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim()) || 'Email không đúng định dạng'
            })}
          />
        </Field>

        <Field label='Địa chỉ' htmlFor='customer-address' error={errors.address?.message} hint='Tối đa 500 ký tự.'>
          <Textarea
            id='customer-address'
            rows={2}
            maxLength={500}
            placeholder='Số nhà, đường, phường/xã, quận/huyện, tỉnh/thành phố'
            error={!!errors.address}
            {...register('address', { maxLength: { value: 500, message: 'Địa chỉ tối đa 500 ký tự' } })}
          />
        </Field>

        <Field
          label='Ghi chú'
          htmlFor='customer-note'
          error={errors.note?.message}
          hint={
            isEditing
              ? 'Để trống để giữ nguyên ghi chú cũ. Ghi chú hiện không được trả về khi sửa.'
              : 'Tối đa 500 ký tự.'
          }
        >
          <Textarea
            id='customer-note'
            rows={2}
            maxLength={500}
            placeholder='Ghi chú thêm về khách hàng (không bắt buộc)'
            error={!!errors.note}
            {...register('note', { maxLength: { value: 500, message: 'Ghi chú tối đa 500 ký tự' } })}
          />
        </Field>
      </form>
    </Dialog>
  )
}

export default CustomerFormModal
