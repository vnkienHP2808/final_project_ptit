import type { MutableRefObject } from 'react'
import { Controller, type Control, type FieldErrors } from 'react-hook-form'
import { Field, NumberInput } from '@/shared/design-system'
import type { SalaryRuleKey, SalaryRuleUnit } from '@/shared/types/salary-rule.type'
import { SALARY_RULE_UNIT_LABELS } from '../../../../salary-rule.constant'
import type { SalaryRuleFormValues, SalaryRuleInputErrors, SalaryRuleInputField } from '../../salary-rule-form.type'
import { VALUE_DECIMALS, VALUE_HINTS, validateRuleValue } from '../../salary-rule-form.util'

interface SalaryRuleValueFieldProps {
  control: Control<SalaryRuleFormValues>
  errors: FieldErrors<SalaryRuleFormValues>
  unit: SalaryRuleUnit
  /** Mã đang chọn: đổi mã thì ô hiển thị lại từ giá trị mới, xóa chữ gõ dở */
  ruleKey: SalaryRuleKey | null
  inputErrors: MutableRefObject<SalaryRuleInputErrors>
  onInvalidChange: (field: SalaryRuleInputField, message: string | null) => void
}

const SalaryRuleValueField = ({
  control,
  errors,
  unit,
  ruleKey,
  inputErrors,
  onInvalidChange
}: SalaryRuleValueFieldProps) => (
  <Field
    label='Giá trị'
    htmlFor='salary-rule-value'
    required
    error={errors.ruleValue?.message}
    hint={VALUE_HINTS[unit]}
  >
    <Controller
      control={control}
      name='ruleValue'
      rules={{ validate: (value) => inputErrors.current.ruleValue ?? validateRuleValue(value, unit) }}
      render={({ field }) => {
        // Tỷ lệ lưu dạng phân số (0,105) nhưng nhập theo % (10,5)
        const displayValue =
          unit === 'RATE' && field.value !== null ? Number((field.value * 100).toFixed(4)) : field.value

        return (
          // Không đặt min/max cho ô: số ngoài khoảng vẫn vào luật ở trên để báo đúng câu lỗi theo đơn vị
          <NumberInput
            id='salary-rule-value'
            ref={field.ref}
            value={displayValue}
            onChange={(value) => {
              if (unit === 'RATE') {
                field.onChange(value === null ? null : Number((value / 100).toFixed(6)))
                return
              }
              field.onChange(value)
            }}
            onBlur={field.onBlur}
            onInvalidChange={(message) => onInvalidChange('ruleValue', message)}
            decimals={VALUE_DECIMALS[unit]}
            suffix={SALARY_RULE_UNIT_LABELS[unit]}
            resetKey={ruleKey}
            error={Boolean(errors.ruleValue)}
          />
        )
      }}
    />
  </Field>
)

export default SalaryRuleValueField
