import { Flex, Select, Tag } from 'antd'
import { Controller, type Control, type FieldErrors } from 'react-hook-form'
import type { SalaryRule, SalaryRuleKey, SalaryRuleUnit } from '@/shared/types/salary-rule.type'
import {
  SALARY_RULE_KEY_OPTIONS,
  SALARY_RULE_TYPE_META,
  SALARY_RULE_UNIT_LABELS
} from '../../../../salary-rule.constant'
import type { SalaryRuleKeyMeta, SalaryRuleTypeMeta } from '../../../../salary-rule.constant'
import type { SalaryRuleFormValues } from '../../salary-rule-form.type'
import FormField from '../form-layout'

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
      <div className='rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5'>
        <div className='text-xs text-slate-500'>Quy tắc đang cập nhật</div>
        <Flex align='center' gap={8} wrap className='mt-1'>
          <Tag color={SALARY_RULE_TYPE_META[rule.ruleType].color}>{SALARY_RULE_TYPE_META[rule.ruleType].label}</Tag>
          <span className='text-sm font-medium text-slate-800'>{rule.label}</span>
        </Flex>
      </div>
    )
  }

  return (
    <>
      <FormField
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
            <Select
              {...field}
              value={field.value ?? undefined}
              onChange={(value: SalaryRuleKey) => {
                field.onChange(value)
                // Đổi mã thì đơn vị đổi theo, xóa giá trị cũ để tránh nhập sai đơn vị
                onRuleKeyChange()
              }}
              options={SALARY_RULE_KEY_OPTIONS}
              showSearch
              optionFilterProp='label'
              placeholder='Chọn quy tắc cần cấu hình'
              size='large'
              status={errors.ruleKey ? 'error' : undefined}
            />
          )}
        />
      </FormField>

      {selectedMeta && typeMeta && (
        <div className='flex flex-wrap items-center gap-2 rounded-xl border border-blue-100 bg-blue-50/70 px-3 py-2.5 text-xs'>
          <Tag color={typeMeta.color} className='!mr-0'>
            {typeMeta.label}
          </Tag>
          <span className='text-slate-600'>
            Đơn vị: <strong>{SALARY_RULE_UNIT_LABELS[unit]}</strong>
          </span>
        </div>
      )}
    </>
  )
}

export default SalaryRuleSelection
