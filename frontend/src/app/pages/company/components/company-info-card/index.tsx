import { useEffect, useState, type ReactNode } from 'react'
import { Button, Card, Flex, Input, Tag } from 'antd'
import {
  BarcodeOutlined,
  CheckCircleOutlined,
  ExclamationCircleOutlined,
  MailOutlined,
  PhoneOutlined,
  SaveOutlined,
  ShopOutlined
} from '@ant-design/icons'
import { Controller, useForm } from 'react-hook-form'
import type { Company, UpdateCompanyRequest } from '@/shared/types/company.type'

interface CompanyInfoCardProps {
  company: Company
  onSave: (payload: UpdateCompanyRequest) => Promise<boolean>
}

interface CompanyInfoFormValues {
  name: string
  taxCode: string
  address: string
  phone: string
  email: string
}

interface FormFieldProps {
  label: string
  error?: string
  hint?: string
  required?: boolean
  children: ReactNode
}

const FormField = ({ label, error, hint, required, children }: FormFieldProps) => (
  <label className='flex flex-col gap-1.5'>
    <span className='text-sm font-medium text-slate-700'>
      {label}
      {required && <span className='ml-0.5 text-red-500'>*</span>}
    </span>
    {children}
    {error ? (
      <span className='text-xs text-red-500'>{error}</span>
    ) : hint ? (
      <span className='text-xs text-slate-400'>{hint}</span>
    ) : null}
  </label>
)

const toFormValues = (company: Company): CompanyInfoFormValues => ({
  name: company.name ?? '',
  taxCode: company.taxCode ?? '',
  address: company.address ?? '',
  phone: company.phone ?? '',
  email: company.email ?? ''
})

// Ô trống thì gửi null để backend lưu NULL thay vì chuỗi rỗng
const toNullable = (value: string) => {
  const trimmed = value.trim()
  return trimmed.length > 0 ? trimmed : null
}

const CompanyInfoCard = ({ company, onSave }: CompanyInfoCardProps) => {
  const {
    control,
    handleSubmit,
    reset,
    formState: { errors, isDirty }
  } = useForm<CompanyInfoFormValues>({ defaultValues: toFormValues(company) })
  const [isSubmitting, setIsSubmitting] = useState(false)

  const isComplete = Boolean(company.name && company.taxCode)

  // Hồ sơ đổi (lần đầu tải hoặc sau khi lưu) thì đưa form về đúng dữ liệu mới
  useEffect(() => {
    reset(toFormValues(company))
  }, [company, reset])

  const handleSave = handleSubmit(async (values) => {
    const payload: UpdateCompanyRequest = {
      name: values.name.trim(),
      taxCode: values.taxCode.trim(),
      address: toNullable(values.address),
      phone: toNullable(values.phone),
      email: toNullable(values.email)
    }

    setIsSubmitting(true)
    try {
      const isSaved = await onSave(payload)
      if (isSaved) {
        reset({
          name: payload.name,
          taxCode: payload.taxCode,
          address: payload.address ?? '',
          phone: payload.phone ?? '',
          email: payload.email ?? ''
        })
      }
    } finally {
      setIsSubmitting(false)
    }
  })

  return (
    <Card
      className='!shadow-sm'
      title={
        <Flex align='center' gap={8}>
          <ShopOutlined className='text-blue-600' />
          <span>Thông tin doanh nghiệp</span>
        </Flex>
      }
      extra={
        <Flex align='center' gap={4} wrap>
          <Tag color='blue' icon={<BarcodeOutlined />}>
            MST: {company.taxCode || '—'}
          </Tag>
          {isComplete ? (
            <Tag color='green' icon={<CheckCircleOutlined />}>
              Đã cập nhật
            </Tag>
          ) : (
            <Tag color='orange' icon={<ExclamationCircleOutlined />}>
              Thiếu thông tin
            </Tag>
          )}
        </Flex>
      }
    >
      <form onSubmit={handleSave} noValidate className='flex flex-col gap-4'>
        <FormField label='Tên doanh nghiệp' required error={errors.name?.message} hint='Tối đa 255 ký tự.'>
          <Controller
            control={control}
            name='name'
            rules={{
              required: 'Vui lòng nhập tên doanh nghiệp',
              maxLength: { value: 255, message: 'Tên doanh nghiệp tối đa 255 ký tự' },
              validate: (value) => value.trim().length > 0 || 'Vui lòng nhập tên doanh nghiệp'
            }}
            render={({ field }) => (
              <Input
                {...field}
                prefix={<ShopOutlined className='text-slate-400' />}
                placeholder='Ví dụ: Cửa hàng tiện lợi SmallBiz'
                maxLength={255}
                status={errors.name ? 'error' : undefined}
              />
            )}
          />
        </FormField>

        <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
          <FormField
            label='Mã số thuế'
            required
            error={errors.taxCode?.message}
            hint='10 chữ số, hoặc 10 chữ số - 3 chữ số (chi nhánh).'
          >
            <Controller
              control={control}
              name='taxCode'
              rules={{
                required: 'Vui lòng nhập mã số thuế',
                pattern: {
                  value: /^\d{10}(-\d{3})?$/,
                  message: 'Mã số thuế gồm 10 chữ số, hoặc 10 chữ số - 3 chữ số'
                }
              }}
              render={({ field }) => (
                <Input
                  {...field}
                  prefix={<BarcodeOutlined className='text-slate-400' />}
                  placeholder='Ví dụ: 0312345678'
                  maxLength={14}
                  status={errors.taxCode ? 'error' : undefined}
                />
              )}
            />
          </FormField>

          <FormField label='Điện thoại' error={errors.phone?.message} hint='Không bắt buộc. Ví dụ: 0901234567.'>
            <Controller
              control={control}
              name='phone'
              rules={{
                maxLength: { value: 20, message: 'Số điện thoại tối đa 20 ký tự' },
                validate: (value) =>
                  value.trim().length === 0 ||
                  /^(0|\+84)\d{9,10}$/.test(value.trim()) ||
                  'Số điện thoại không hợp lệ'
              }}
              render={({ field }) => (
                <Input
                  {...field}
                  prefix={<PhoneOutlined className='text-slate-400' />}
                  placeholder='Ví dụ: 0901234567'
                  maxLength={20}
                  status={errors.phone ? 'error' : undefined}
                />
              )}
            />
          </FormField>
        </div>

        <FormField label='Email' error={errors.email?.message} hint='Không bắt buộc.'>
          <Controller
            control={control}
            name='email'
            rules={{
              maxLength: { value: 100, message: 'Email tối đa 100 ký tự' },
              validate: (value) =>
                value.trim().length === 0 ||
                /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim()) ||
                'Email không hợp lệ'
            }}
            render={({ field }) => (
              <Input
                {...field}
                prefix={<MailOutlined className='text-slate-400' />}
                placeholder='Ví dụ: lienhe@smallbiz.vn'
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
                placeholder='Ví dụ: 12 Nguyễn Văn Cừ, Quận 5, TP.HCM'
                maxLength={500}
                autoSize={{ minRows: 2, maxRows: 4 }}
                status={errors.address ? 'error' : undefined}
              />
            )}
          />
        </FormField>

        <Flex justify='flex-end' gap={8}>
          <Button onClick={() => reset(toFormValues(company))} disabled={!isDirty || isSubmitting}>
            Hoàn tác
          </Button>
          <Button type='primary' htmlType='submit' icon={<SaveOutlined />} loading={isSubmitting} disabled={!isDirty}>
            Lưu thông tin
          </Button>
        </Flex>
      </form>
    </Card>
  )
}

export default CompanyInfoCard
