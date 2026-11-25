import { useEffect, useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { Button, Card, Field, Input, Select, Tag } from '@/shared/design-system'
import type { BusinessType, Company, UpdateTaxProfileRequest, VatMethod } from '@/shared/types/company.type'

interface TaxProfileCardProps {
  company: Company
  onSave: (payload: UpdateTaxProfileRequest) => Promise<boolean>
}

interface TaxProfileValues {
  businessType: BusinessType
  vatMethod: VatMethod
  mainIndustry: string
}

/**
 * Ba loại hình theo REPORT_ERD.md 4.1; luật đối xử khác nhau (lương chủ doanh nghiệp tư nhân không được trừ khi tính
 * thuế TNDN, hộ kinh doanh nộp theo doanh thu).
 */
const BUSINESS_TYPES = [
  { value: 'COMPANY', label: 'Công ty TNHH, cổ phần' },
  { value: 'SOLE_PROPRIETOR', label: 'Doanh nghiệp tư nhân' },
  { value: 'HOUSEHOLD', label: 'Hộ, cá nhân kinh doanh' },
  { value: 'UNKNOWN', label: 'Chưa khai' }
]
const VAT_METHODS = [
  { value: 'DEDUCTION', label: 'Khấu trừ' },
  { value: 'DIRECT', label: 'Trực tiếp trên doanh thu' },
  { value: 'UNKNOWN', label: 'Chưa khai' }
]

const toFormValues = (company: Company): TaxProfileValues => ({
  businessType: company.businessType ?? 'UNKNOWN',
  vatMethod: company.vatMethod ?? 'UNKNOWN',
  mainIndustry: company.mainIndustry ?? ''
})

/**
 * Hồ sơ thuế của công ty: Trợ lý AI dùng chung cho mọi tài khoản và mọi câu hỏi, nhân viên không phải tự chọn
 * (spec 2026-11-17-company-profile-design). Lưu riêng qua PUT /api/company/{id}/tax-profile.
 */
const TaxProfileCard = ({ company, onSave }: TaxProfileCardProps) => {
  const {
    control,
    handleSubmit,
    reset,
    formState: { errors, isDirty }
  } = useForm<TaxProfileValues>({ defaultValues: toFormValues(company) })
  const [isSubmitting, setIsSubmitting] = useState(false)
  const configured = (company.businessType ?? 'UNKNOWN') !== 'UNKNOWN' && Boolean(company.mainIndustry)

  useEffect(() => {
    reset(toFormValues(company))
  }, [company, reset])

  const handleSave = handleSubmit(async (values) => {
    const industry = values.mainIndustry.trim()
    const payload: UpdateTaxProfileRequest = {
      businessType: values.businessType,
      vatMethod: values.vatMethod,
      // Chuỗi rỗng: backend xóa ngành nghề
      mainIndustry: industry
    }
    setIsSubmitting(true)
    try {
      const isSaved = await onSave(payload)
      if (isSaved) reset({ ...values, mainIndustry: industry })
    } finally {
      setIsSubmitting(false)
    }
  })

  return (
    <Card
      icon='safety-certificate'
      title='Thông tin thuế'
      actions={
        configured ? (
          <Tag tone='success' icon='check-circle'>
            Đã khai
          </Tag>
        ) : (
          <Tag tone='warning' icon='exclamation-circle'>
            Chưa khai đủ
          </Tag>
        )
      }
    >
      <p className='text-text-secondary mb-4 text-sm'>
        Trợ lý AI dùng các thông tin này cho mọi câu hỏi của mọi tài khoản trong doanh nghiệp.
      </p>
      <form onSubmit={handleSave} noValidate className='flex flex-col gap-4'>
        <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
          <Field label='Loại hình' htmlFor='tax-business-type' hint='Luật thuế áp dụng khác nhau theo loại hình.'>
            <Controller
              control={control}
              name='businessType'
              render={({ field }) => <Select {...field} id='tax-business-type' options={BUSINESS_TYPES} />}
            />
          </Field>
          <Field label='Phương pháp tính thuế GTGT' htmlFor='tax-vat-method'>
            <Controller
              control={control}
              name='vatMethod'
              render={({ field }) => <Select {...field} id='tax-vat-method' options={VAT_METHODS} />}
            />
          </Field>
        </div>
        <Field
          label='Ngành nghề chính'
          htmlFor='tax-main-industry'
          error={errors.mainIndustry?.message}
          hint='Ví dụ: Bán lẻ hàng tiêu dùng (siêu thị mini). Có thể ghi thêm mã ngành VSIC.'
        >
          <Controller
            control={control}
            name='mainIndustry'
            rules={{ maxLength: { value: 255, message: 'Ngành nghề chính tối đa 255 ký tự' } }}
            render={({ field }) => (
              <Input
                {...field}
                id='tax-main-industry'
                icon='shop'
                maxLength={255}
                placeholder='Ví dụ: Bán lẻ'
                error={Boolean(errors.mainIndustry)}
              />
            )}
          />
        </Field>
        <div className='flex justify-end gap-2'>
          <Button onClick={() => reset(toFormValues(company))} disabled={!isDirty || isSubmitting}>
            Hoàn tác
          </Button>
          <Button variant='primary' type='submit' icon='save' loading={isSubmitting} disabled={!isDirty}>
            Lưu thông tin thuế
          </Button>
        </div>
      </form>
    </Card>
  )
}

export default TaxProfileCard
