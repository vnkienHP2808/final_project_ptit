import dayjs from 'dayjs'
import type { SalaryRule, SalaryRuleUnit } from '@/shared/types/salary-rule.type'
import type { SalaryRuleFormValues } from './salary-rule-form.type'

const toFormValues = (rule: SalaryRule | null): SalaryRuleFormValues => ({
  ruleKey: rule?.ruleKey ?? null,
  ruleValue: rule ? Number(rule.ruleValue) : null,
  effectiveFrom: rule ? dayjs(rule.effectiveFrom) : dayjs(),
  effectiveTo: rule?.effectiveTo ? dayjs(rule.effectiveTo) : null,
  description: rule?.description ?? ''
})

const VALUE_HINTS: Record<SalaryRuleUnit, string> = {
  VND: 'Nhập số tiền, hệ thống tự thêm dấu phân cách hàng nghìn.',
  RATE: 'Nhập theo % (ví dụ 10,5 tương ứng tỷ lệ 0,105).',
  MULTIPLIER: 'Hệ số nhân lớn hơn 0 (ví dụ 1,5).',
  DAYS: 'Số ngày nguyên, từ 0 đến 31.',
  HOURS: 'Số giờ lớn hơn 0 và không quá 24.'
}

const validateRuleValue = (value: number | null, unit: SalaryRuleUnit) => {
  if (value === null || Number.isNaN(value)) return 'Vui lòng nhập giá trị cho quy tắc'
  if (value < 0) return 'Giá trị không được âm'

  switch (unit) {
    case 'RATE':
      return value <= 1 || 'Tỷ lệ phải nằm trong khoảng 0–100%'
    case 'MULTIPLIER':
      return (value > 0 && value <= 100) || 'Hệ số phải lớn hơn 0 và không quá 100'
    case 'DAYS':
      return (Number.isInteger(value) && value <= 31) || 'Số ngày phải là số nguyên từ 0 đến 31'
    case 'HOURS':
      return (value > 0 && value <= 24) || 'Số giờ phải lớn hơn 0 và không quá 24'
    case 'VND':
      return value <= 99999999999 || 'Giá trị vượt quá giới hạn lưu trữ'
    default:
      return true
  }
}

const getValueInputConfig = (unit: SalaryRuleUnit) => ({
  max: unit === 'RATE' ? 100 : unit === 'DAYS' ? 31 : unit === 'HOURS' ? 24 : unit === 'MULTIPLIER' ? 100 : 99999999999,
  step: unit === 'MULTIPLIER' ? 0.1 : unit === 'HOURS' ? 0.5 : 1,
  precision: unit === 'DAYS' || unit === 'VND' ? 0 : undefined
})

export { toFormValues, VALUE_HINTS, validateRuleValue, getValueInputConfig }
