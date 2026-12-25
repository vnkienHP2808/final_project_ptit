import type { MutableRefObject } from 'react'
import { Controller, type Control, type FieldErrors, type UseFormRegister } from 'react-hook-form'
import type { Dayjs } from 'dayjs'
import { DatePicker, Field, Textarea } from '@/shared/design-system'
import type { SalaryRuleFormValues, SalaryRuleInputErrors, SalaryRuleInputField } from '../../salary-rule-form.type'

interface SalaryRuleValidityFieldsProps {
  control: Control<SalaryRuleFormValues>
  register: UseFormRegister<SalaryRuleFormValues>
  errors: FieldErrors<SalaryRuleFormValues>
  effectiveFrom: Dayjs | null
  inputErrors: MutableRefObject<SalaryRuleInputErrors>
  onInvalidChange: (field: SalaryRuleInputField, message: string | null) => void
}

const SalaryRuleValidityFields = ({
  control,
  register,
  errors,
  effectiveFrom,
  inputErrors,
  onInvalidChange
}: SalaryRuleValidityFieldsProps) => (
  <>
    <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
      <Field label='Bắt đầu hiệu lực' htmlFor='salary-rule-from' required error={errors.effectiveFrom?.message}>
        <Controller
          control={control}
          name='effectiveFrom'
          rules={{
            validate: (value) =>
              inputErrors.current.effectiveFrom ?? (value ? true : 'Vui lòng chọn ngày bắt đầu hiệu lực')
          }}
          render={({ field }) => (
            <DatePicker
              id='salary-rule-from'
              value={field.value}
              onChange={field.onChange}
              onInvalidChange={(message) => onInvalidChange('effectiveFrom', message)}
              placeholder='Chọn ngày'
              error={Boolean(errors.effectiveFrom)}
            />
          )}
        />
      </Field>

      <Field
        label='Kết thúc hiệu lực'
        htmlFor='salary-rule-to'
        error={errors.effectiveTo?.message}
        hint='Để trống nếu quy tắc còn hiệu lực vô thời hạn.'
      >
        <Controller
          control={control}
          name='effectiveTo'
          rules={{
            validate: (value) => {
              // Chữ gõ sai cũng cho null như ô trống: không được lưu thành "không giới hạn"
              if (inputErrors.current.effectiveTo) return inputErrors.current.effectiveTo
              if (!value || !effectiveFrom) return true
              return (
                !value.startOf('day').isBefore(effectiveFrom.startOf('day')) ||
                'Ngày kết thúc phải sau hoặc bằng ngày bắt đầu'
              )
            }
          }}
          render={({ field }) => (
            // Không đặt minDate: ngày trước ngày bắt đầu vẫn vào luật ở trên để báo đúng câu lỗi cũ
            <DatePicker
              id='salary-rule-to'
              value={field.value}
              onChange={field.onChange}
              onInvalidChange={(message) => onInvalidChange('effectiveTo', message)}
              placeholder='Không giới hạn'
              error={Boolean(errors.effectiveTo)}
            />
          )}
        />
      </Field>
    </div>

    <Field label='Mô tả' htmlFor='salary-rule-description' error={errors.description?.message} hint='Tối đa 500 ký tự.'>
      <Textarea
        id='salary-rule-description'
        rows={2}
        maxLength={500}
        placeholder='Ghi chú thêm về quy tắc này (không bắt buộc)'
        error={Boolean(errors.description)}
        {...register('description', { maxLength: { value: 500, message: 'Mô tả tối đa 500 ký tự' } })}
      />
    </Field>
  </>
)

export default SalaryRuleValidityFields
