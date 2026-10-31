import { Controller, type Control, type FieldErrors } from 'react-hook-form'
import { Combobox, Field, Tag } from '@/shared/design-system'
import type { SalaryRule, SalaryRuleUnit } from '@/shared/types/salary-rule.type'
import {
  SALARY_RULE_KEY_OPTIONS,
  SALARY_RULE_TYPE_META,
  SALARY_RULE_UNIT_LABELS
} from '../../../../salary-rule.constant'
import type { SalaryRuleKeyMeta, SalaryRuleKeyOption, SalaryRuleTypeMeta } from '../../../../salary-rule.constant'
import type { SalaryRuleFormValues } from '../../salary-rule-form.type'

interface SalaryRuleSelectionProps {
  control: Control<SalaryRuleFormValues>
  errors: FieldErrors<SalaryRuleFormValues>
  isEditing: boolean
  rule: SalaryRule | null
  selectedMeta: SalaryRuleKeyMeta | null
  typeMeta: SalaryRuleTypeMeta | null
  unit: SalaryRuleUnit
  onRuleKeyChange: () => void
}

const SalaryRuleSelection = ({
  control,
  errors,
  isEditing,
  rule,
  selectedMeta,
  typeMeta,
  unit,
  onRuleKeyChange
}: SalaryRuleSelectionProps) => {
  if (isEditing && rule) {
    return (
      <div className='border-border-default bg-surface-subtle rounded-control border px-3 py-2.5'>
        <div className='text-text-muted text-xs'>Quy tắc đang cập nhật</div>
        <div className='mt-1 flex flex-wrap items-center gap-2'>
          <Tag tone={SALARY_RULE_TYPE_META[rule.ruleType].tone}>{SALARY_RULE_TYPE_META[rule.ruleType].label}</Tag>
          <span className='text-text-strong text-sm font-medium'>{rule.label}</span>
        </div>
      </div>
    )
  }

  return (
    <>
      <Field
        label='Mã quy tắc'
        required
        error={errors.ruleKey?.message}
        hint='Mỗi mã quy tắc có đơn vị giá trị cố định do hệ thống quy định.'
      >
        <Controller
          control={control}
          name='ruleKey'
          rules={{ required: 'Vui lòng chọn mã quy tắc' }}
          render={({ field }) => (
            <Combobox<SalaryRuleKeyOption>
              aria-label='Mã quy tắc'
              value={SALARY_RULE_KEY_OPTIONS.find((option) => option.value === field.value) ?? null}
              onChange={(option) => {
                const nextKey = option?.value ?? null
                if (nextKey === field.value) return
                field.onChange(nextKey)
                // Đổi mã thì đơn vị đổi theo, xóa giá trị cũ để tránh nhập sai đơn vị
                onRuleKeyChange()
              }}
              options={SALARY_RULE_KEY_OPTIONS}
              getLabel={(option) => option.label}
              getKey={(option) => option.value}
              placeholder='Chọn quy tắc cần cấu hình'
              error={Boolean(errors.ruleKey)}
            />
          )}
        />
      </Field>

      {selectedMeta && typeMeta && (
        <div className='bg-status-info-bg border-status-info-border rounded-control flex flex-wrap items-center gap-2 border px-3 py-2.5 text-xs'>
          <Tag tone={typeMeta.tone}>{typeMeta.label}</Tag>
          <span className='text-text-secondary'>
            Đơn vị: <strong>{SALARY_RULE_UNIT_LABELS[unit]}</strong>
          </span>
        </div>
      )}
    </>
  )
}

export default SalaryRuleSelection
