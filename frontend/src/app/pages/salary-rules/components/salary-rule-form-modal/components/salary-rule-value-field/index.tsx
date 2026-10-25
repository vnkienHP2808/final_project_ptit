import { InputNumber } from 'antd'
import { Controller, type Control, type FieldErrors } from 'react-hook-form'
import type { SalaryRuleUnit } from '@/shared/types/salary-rule.type'
import { SALARY_RULE_UNIT_LABELS } from '../../../../salary-rule.constant'
import type { SalaryRuleFormValues } from '../../salary-rule-form.type'
import { getValueInputConfig, VALUE_HINTS, validateRuleValue } from '../../salary-rule-form.util'
import FormField from '../form-layout'

interface SalaryRuleValueFieldProps {
  control: Control<SalaryRuleFormValues>
  errors: FieldErrors<SalaryRuleFormValues>
  unit: SalaryRuleUnit
}

const SalaryRuleValueField = ({ control, errors, unit }: SalaryRuleValueFieldProps) => {
  const valueConfig = getValueInputConfig(unit)

  return (
    <FormField label='Giá trị' required error={errors.ruleValue?.message} hint={VALUE_HINTS[unit]}>
      <Controller
        control={control}
        name='ruleValue'
        rules={{ validate: (value) => validateRuleValue(value, unit) }}
        render={({ field }) => {
          const displayValue =
            unit === 'RATE' && field.value !== null ? Number((field.value * 100).toFixed(4)) : field.value

          return (
            <InputNumber
              value={displayValue}
              onChange={(value) => {
                if (unit === 'RATE') {
                  field.onChange(value === null ? null : Number((value / 100).toFixed(6)))
                  return
                }
                field.onChange(value)
              }}
              min={0}
              max={valueConfig.max}
              step={valueConfig.step}
              precision={valueConfig.precision}
              addonAfter={SALARY_RULE_UNIT_LABELS[unit]}
              className='!w-full'
              status={errors.ruleValue ? 'error' : undefined}
              formatter={unit === 'VND' ? (value) => `${value ?? ''}`.replace(/\B(?=(\d{3})+(?!\d))/g, '.') : undefined}
              parser={unit === 'VND' ? (value) => Number(value?.replace(/\./g, '') ?? 0) : undefined}
            />
          )
        }}
      />
    </FormField>
  )
}

export default SalaryRuleValueField
