import { useEffect, useState } from 'react'
import { Button, Flex, Input, Modal, Select } from 'antd'
import { ContactsOutlined } from '@ant-design/icons'
import { Controller, useForm } from 'react-hook-form'
import FormField from '@/shared/components/form-field'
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
    <Modal
      open={open}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-sky-50 text-sky-600'>
            <ContactsOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>{isEditing ? 'Cập nhật khách hàng' : 'Thêm khách hàng mới'}</div>
            <div className='text-xs font-normal text-slate-500'>
              Mã khách hàng được hệ thống tự sinh theo dạng KH-#####
            </div>
          </div>
        </Flex>
      }
      onCancel={onCancel}
      width={620}
      maskClosable={!isSubmitting}
      footer={
        <Flex justify='flex-end' gap={8}>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button type='primary' loading={isSubmitting} onClick={handleSave}>
            {isEditing ? 'Lưu thay đổi' : 'Tạo khách hàng'}
          </Button>
        </Flex>
      }
    >
      <form onSubmit={handleSave} noValidate className='mt-4 flex flex-col gap-4'>
        <FormField label='Tên khách hàng' required error={errors.name?.message} hint='Tối đa 255 ký tự.'>
          <Controller
            control={control}
            name='name'
            rules={{
              required: 'Vui lòng nhập tên khách hàng',
              maxLength: { value: 255, message: 'Tên khách hàng tối đa 255 ký tự' },
              validate: (value) => value.trim().length > 0 || 'Vui lòng nhập tên khách hàng'
            }}
            render={({ field }) => (
              <Input
                {...field}
                placeholder='Ví dụ: Nguyễn Văn An'
                maxLength={255}
                status={errors.name ? 'error' : undefined}
              />
            )}
          />
        </FormField>

        <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
          <FormField label='Số điện thoại' error={errors.phone?.message} hint='10 số, bắt đầu bằng 0. Có thể để trống.'>
            <Controller
              control={control}
              name='phone'
              rules={{
                validate: (value) =>
                  !value.trim() || /^0\d{9}$/.test(value.trim()) || 'Số điện thoại phải gồm 10 số và bắt đầu bằng 0'
              }}
              render={({ field }) => (
                <Input {...field} placeholder='0900000000' maxLength={10} status={errors.phone ? 'error' : undefined} />
              )}
            />
          </FormField>

          <FormField
            label='Nhóm khách hàng'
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
            <Controller
              control={control}
              name='customerGroup'
              rules={{ required: 'Vui lòng chọn nhóm khách hàng' }}
              render={({ field }) => (
                <Select<CustomerGroup>
                  value={field.value}
                  onChange={field.onChange}
                  loading={isLoadingPolicies}
                  options={groupOptions}
                />
              )}
            />
          </FormField>
        </div>

        <FormField label='Email' error={errors.email?.message} hint='Tối đa 100 ký tự.'>
          <Controller
            control={control}
            name='email'
            rules={{
              maxLength: { value: 100, message: 'Email tối đa 100 ký tự' },
              validate: (value) =>
                !value.trim() || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim()) || 'Email không đúng định dạng'
            }}
            render={({ field }) => (
              <Input
                {...field}
                placeholder='khachhang@example.com'
                maxLength={100}
                status={errors.email ? 'error' : undefined}
              />
            )}
          />
        </FormField>

        <FormField label='Địa chỉ' error={errors.address?.message} hint='Tối đa 500 ký tự.'>
          <Controller
            control={control}
            name='address'
            rules={{ maxLength: { value: 500, message: 'Địa chỉ tối đa 500 ký tự' } }}
            render={({ field }) => (
              <Input.TextArea
                {...field}
                rows={2}
                maxLength={500}
                placeholder='Số nhà, đường, phường/xã, quận/huyện, tỉnh/thành phố'
              />
            )}
          />
        </FormField>

        <FormField
          label='Ghi chú'
          error={errors.note?.message}
          hint={
            isEditing
              ? 'Để trống để giữ nguyên ghi chú cũ. Ghi chú hiện không được trả về khi sửa.'
              : 'Tối đa 500 ký tự.'
          }
        >
          <Controller
            control={control}
            name='note'
            rules={{ maxLength: { value: 500, message: 'Ghi chú tối đa 500 ký tự' } }}
            render={({ field }) => (
              <Input.TextArea
                {...field}
                rows={2}
                maxLength={500}
                placeholder='Ghi chú thêm về khách hàng (không bắt buộc)'
              />
            )}
          />
        </FormField>
      </form>
    </Modal>
  )
}

export default CustomerFormModal
