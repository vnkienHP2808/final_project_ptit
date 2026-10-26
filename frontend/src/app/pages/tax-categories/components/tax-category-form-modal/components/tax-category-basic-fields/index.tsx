import { Flex, Input, InputNumber, Tag } from 'antd'
import { TagOutlined } from '@ant-design/icons'
import { Controller, type Control, type FieldErrors } from 'react-hook-form'
import { RATE_PRESETS } from '../../tax-category-form.util'
import type { TaxCategoryFormValues } from '../../tax-category-form.type'
import FormField from '../form-layout'

interface TaxCategoryBasicFieldsProps {
  control: Control<TaxCategoryFormValues>
  errors: FieldErrors<TaxCategoryFormValues>
  isEditing: boolean
  onApplyPreset: (rate: number) => void
}

const TaxCategoryBasicFields = ({ control, errors, isEditing, onApplyPreset }: TaxCategoryBasicFieldsProps) => (
  <>
    <FormField label='Tên mức thuế' required error={errors.name?.message} hint='Ví dụ: VAT 8% – áp dụng từ 01/07/2026'>
      <Controller
        control={control}
        name='name'
        rules={{
          required: 'Vui lòng nhập tên mức thuế',
          maxLength: { value: 100, message: 'Tên mức thuế tối đa 100 ký tự' },
          validate: (value) => value.trim().length > 0 || 'Vui lòng nhập tên mức thuế'
        }}
        render={({ field }) => (
          <Input
            {...field}
            prefix={<TagOutlined className='text-slate-400' />}
            placeholder='Ví dụ: VAT 8%'
            maxLength={100}
            status={errors.name ? 'error' : undefined}
          />
        )}
      />
    </FormField>

    <FormField label='Thuế suất' required error={errors.rate?.message} hint='Nhập từ 0 đến 100%.'>
      <Controller
        control={control}
        name='rate'
        rules={{
          required: 'Vui lòng nhập thuế suất',
          min: { value: 0, message: 'Thuế suất không được nhỏ hơn 0%' },
          max: { value: 100, message: 'Thuế suất không được lớn hơn 100%' }
        }}
        render={({ field }) => (
          <InputNumber
            value={field.value}
            onChange={(value) => field.onChange(value)}
            min={0}
            max={100}
            precision={2}
            addonAfter='%'
            placeholder='Ví dụ: 8'
            className='!w-full'
            status={errors.rate ? 'error' : undefined}
          />
        )}
      />
      {!isEditing && (
        <Flex align='center' gap={6} wrap className='mt-1'>
          <span className='text-xs text-slate-400'>Chọn nhanh:</span>
          {RATE_PRESETS.map((rate) => (
            <Tag
              key={rate}
              className='!m-0 cursor-pointer !rounded-full px-2.5 hover:!border-blue-400 hover:!text-blue-600'
              onClick={() => onApplyPreset(rate)}
            >
              {rate}%
            </Tag>
          ))}
        </Flex>
      )}
    </FormField>
  </>
)

export default TaxCategoryBasicFields
