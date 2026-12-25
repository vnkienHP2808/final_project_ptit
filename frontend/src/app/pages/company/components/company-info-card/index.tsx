import { useEffect, useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { Button, Card, Field, Input, Tag, Textarea } from '@/shared/design-system'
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
      icon='shop'
      title='Thông tin doanh nghiệp'
      actions={
        <div className='flex flex-wrap items-center gap-1'>
          <Tag tone='info' icon='barcode'>
            MST: {company.taxCode || '—'}
          </Tag>
          {isComplete ? (
            <Tag tone='success' icon='check-circle'>
              Đã cập nhật
            </Tag>
          ) : (
            <Tag tone='warning' icon='exclamation-circle'>
              Thiếu thông tin
            </Tag>
          )}
        </div>
      }
    >
      <form onSubmit={handleSave} noValidate className='flex flex-col gap-4'>
        <Field
          label='Tên doanh nghiệp'
          htmlFor='company-name'
          required
          error={errors.name?.message}
          hint='Tối đa 255 ký tự.'
        >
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
                id='company-name'
                icon='shop'
                placeholder='Ví dụ: Cửa hàng tiện lợi SmallBiz'
                maxLength={255}
                error={Boolean(errors.name)}
              />
            )}
          />
        </Field>

        <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
          <Field
            label='Mã số thuế'
            htmlFor='company-tax-code'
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
                  id='company-tax-code'
                  icon='barcode'
                  placeholder='Ví dụ: 0312345678'
                  maxLength={14}
                  error={Boolean(errors.taxCode)}
                />
              )}
            />
          </Field>

          <Field
            label='Điện thoại'
            htmlFor='company-phone'
            error={errors.phone?.message}
            hint='Không bắt buộc. Ví dụ: 0901234567.'
          >
            <Controller
              control={control}
              name='phone'
              rules={{
                maxLength: { value: 20, message: 'Số điện thoại tối đa 20 ký tự' },
                validate: (value) =>
                  value.trim().length === 0 || /^(0|\+84)\d{9,10}$/.test(value.trim()) || 'Số điện thoại không hợp lệ'
              }}
              render={({ field }) => (
                <Input
                  {...field}
                  id='company-phone'
                  icon='phone'
                  type='tel'
                  placeholder='Ví dụ: 0901234567'
                  maxLength={20}
                  error={Boolean(errors.phone)}
                />
              )}
            />
          </Field>
        </div>

        <Field label='Email' htmlFor='company-email' error={errors.email?.message} hint='Không bắt buộc.'>
          <Controller
            control={control}
            name='email'
            rules={{
              maxLength: { value: 100, message: 'Email tối đa 100 ký tự' },
              validate: (value) =>
                value.trim().length === 0 || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim()) || 'Email không hợp lệ'
            }}
            render={({ field }) => (
              <Input
                {...field}
                id='company-email'
                icon='mail'
                placeholder='Ví dụ: lienhe@smallbiz.vn'
                maxLength={100}
                error={Boolean(errors.email)}
              />
            )}
          />
        </Field>

        <Field label='Địa chỉ' htmlFor='company-address' error={errors.address?.message} hint='Tối đa 500 ký tự.'>
          <Controller
            control={control}
            name='address'
            rules={{ maxLength: { value: 500, message: 'Địa chỉ tối đa 500 ký tự' } }}
            render={({ field }) => (
              <Textarea
                {...field}
                id='company-address'
                placeholder='Ví dụ: 12 Nguyễn Văn Cừ, Quận 5, TP.HCM'
                maxLength={500}
                rows={3}
                error={Boolean(errors.address)}
              />
            )}
          />
        </Field>

        <div className='flex justify-end gap-2'>
          <Button onClick={() => reset(toFormValues(company))} disabled={!isDirty || isSubmitting}>
            Hoàn tác
          </Button>
          <Button variant='primary' type='submit' icon='save' loading={isSubmitting} disabled={!isDirty}>
            Lưu thông tin
          </Button>
        </div>
      </form>
    </Card>
  )
}

export default CompanyInfoCard
