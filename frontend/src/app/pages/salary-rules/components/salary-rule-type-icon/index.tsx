import type { IconName } from '@/shared/design-system'
import type { SalaryRuleType } from '@/shared/types/salary-rule.type'

const SALARY_RULE_TYPE_ICONS: Record<SalaryRuleType, IconName> = {
  MINIMUM_WAGE: 'bank',
  INSURANCE: 'safety-certificate',
  TAX: 'calculator',
  OVERTIME: 'field-time',
  WORK: 'clock-circle'
}

export default SALARY_RULE_TYPE_ICONS
