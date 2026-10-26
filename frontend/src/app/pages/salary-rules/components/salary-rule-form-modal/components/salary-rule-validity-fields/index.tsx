import { DatePicker, Input } from 'antd'
import { CalendarOutlined } from '@ant-design/icons'
import { Controller, type Control, type FieldErrors } from 'react-hook-form'
import type { Dayjs } from 'dayjs'
import type { SalaryRuleFormValues } from '../../salary-rule-form.type'
import FormField from '../form-layout'

interface SalaryRuleValidityFieldsProps {
  control: Control<SalaryRuleFormValues>
  errors: FieldErrors<SalaryRuleFormValues>
  effectiveFrom: Dayjs
}

const SalaryRuleValidityFields = ({ control, errors, effectiveFrom }: SalaryRuleValidityFieldsProps) => (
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
        hint='Để trống nếu quy tắc còn hiệu lực vô thời hạn.'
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
            rows={2}
            maxLength={500}
            showCount
            placeholder='Ghi chú thêm về quy tắc này (không bắt buộc)'
          />
        )}
      />
    </FormField>
  </>
)

export default SalaryRuleValidityFields
