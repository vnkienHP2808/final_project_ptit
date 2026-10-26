import { DatePicker, Input } from 'antd'
import { CalendarOutlined } from '@ant-design/icons'
import { Controller, type Control, type FieldErrors } from 'react-hook-form'
import type { Dayjs } from 'dayjs'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import type { TaxCategoryFormValues } from '../../tax-category-form.type'
import FormField from '../form-layout'

interface TaxCategoryValidityFieldsProps {
  control: Control<TaxCategoryFormValues>
  errors: FieldErrors<TaxCategoryFormValues>
  isEditing: boolean
  category: TaxCategory | null
  effectiveFrom: Dayjs
}

const TaxCategoryValidityFields = ({
  control,
  errors,
  isEditing,
  category,
  effectiveFrom
}: TaxCategoryValidityFieldsProps) => (
  <>
    <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
      <FormField label='Bắt đầu hiệu lực' required error={errors.effectiveFrom?.message}>
        <Controller
          control={control}
          name='effectiveFrom'
          rules={{ required: 'Vui lòng chọn ngày bắt đầu hiệu lực' }}
          render={({ field }) => (
            <DatePicker
              {...field}
              value={field.value ?? null}
              onChange={(value) => field.onChange(value)}
              format='DD/MM/YYYY'
              placeholder='Chọn ngày'
              className='!w-full'
              suffixIcon={<CalendarOutlined />}
              status={errors.effectiveFrom ? 'error' : undefined}
            />
          )}
        />
      </FormField>

      <FormField
        label='Kết thúc hiệu lực'
        error={errors.effectiveTo?.message}
        hint={
          isEditing && category?.effectiveTo
            ? 'Có thể đổi ngày, không thể xóa giới hạn đã có.'
            : 'Để trống nếu mức thuế không có ngày kết thúc.'
        }
      >
        <Controller
          control={control}
          name='effectiveTo'
          rules={{
            validate: (value) => {
              if (!value || !effectiveFrom) return true
              return (
                !value.startOf('day').isBefore(effectiveFrom.startOf('day')) ||
                'Ngày kết thúc phải sau hoặc bằng ngày bắt đầu'
              )
            }
          }}
          render={({ field }) => (
            <DatePicker
              {...field}
              value={field.value ?? null}
              onChange={(value) => field.onChange(value)}
              format='DD/MM/YYYY'
              placeholder='Không giới hạn'
              className='!w-full'
              suffixIcon={<CalendarOutlined />}
              allowClear={!isEditing || !category?.effectiveTo}
              disabledDate={(current) =>
                Boolean(effectiveFrom && current && current.startOf('day').isBefore(effectiveFrom.startOf('day')))
              }
              status={errors.effectiveTo ? 'error' : undefined}
            />
          )}
        />
      </FormField>
    </div>

    <FormField label='Mô tả' error={errors.description?.message} hint='Tối đa 500 ký tự.'>
      <Controller
        control={control}
        name='description'
        rules={{ maxLength: { value: 500, message: 'Mô tả tối đa 500 ký tự' } }}
        render={({ field }) => (
          <Input.TextArea
            {...field}
            rows={3}
            maxLength={500}
            showCount
            placeholder='Ghi chú thêm về mức thuế này (không bắt buộc)'
          />
        )}
      />
    </FormField>
  </>
)

export default TaxCategoryValidityFields
