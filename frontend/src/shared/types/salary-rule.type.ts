// Khớp với SalaryRuleResponse trong 13-salary-rules.yaml
type SalaryRuleType = 'MINIMUM_WAGE' | 'INSURANCE' | 'TAX' | 'OVERTIME' | 'WORK'
type SalaryRuleUnit = 'VND' | 'RATE' | 'MULTIPLIER' | 'DAYS' | 'HOURS'

type SalaryRuleKey =
  | 'MINIMUM_WAGE_I'
  | 'MINIMUM_WAGE_II'
  | 'MINIMUM_WAGE_III'
  | 'MINIMUM_WAGE_IV'
  | 'INSURANCE_BHXH_BHYT_RATE'
  | 'INSURANCE_BHTN_RATE'
  | 'INSURANCE_FLOOR'
  | 'INSURANCE_BHXH_BHYT_CAP'
  | 'INSURANCE_BHTN_CAP_MULTIPLIER'
  | 'INSURANCE_UNPAID_DAYS_NO_INSURANCE'
  | 'TAX_SELF_DEDUCTION'
  | 'TAX_DEPENDENT_DEDUCTION'
  | 'TAX_PROBATION_THRESHOLD'
  | 'TAX_PROBATION_RATE'
  | 'TAX_MAX_OTHER_DEDUCTION_RATE'
  | 'OVERTIME_NORMAL_RATE'
  | 'OVERTIME_WEEKLY_REST_RATE'
  | 'OVERTIME_HOLIDAY_RATE'
  | 'WORK_HOURS_PER_DAY'

interface SalaryRule {
  id: number
  ruleType: SalaryRuleType
  ruleKey: SalaryRuleKey
  label: string
  ruleValue: number
  unit: SalaryRuleUnit
  effectiveFrom: string // yyyy-MM-dd
  effectiveTo: string | null
  description: string | null
}

interface CreateSalaryRuleRequest {
  ruleKey: SalaryRuleKey
  ruleValue: number
  effectiveFrom: string
  effectiveTo?: string | null
  description?: string
}

interface UpdateSalaryRuleRequest {
  ruleValue: number
  effectiveFrom: string
  effectiveTo?: string | null
  description?: string
}

export type {
  SalaryRule,
  SalaryRuleKey,
  SalaryRuleType,
  SalaryRuleUnit,
  CreateSalaryRuleRequest,
  UpdateSalaryRuleRequest
}
