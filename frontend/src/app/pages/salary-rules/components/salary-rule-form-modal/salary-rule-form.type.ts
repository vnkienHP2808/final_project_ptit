import type { Dayjs } from 'dayjs'
import type { CreateSalaryRuleRequest, SalaryRule, SalaryRuleKey } from '@/shared/types/salary-rule.type'

interface SalaryRuleFormValues {
  ruleKey: SalaryRuleKey | null
  ruleValue: number | null
  effectiveFrom: Dayjs
  effectiveTo: Dayjs | null
  description: string
}

interface SalaryRuleFormModalProps {
  open: boolean
  rule: SalaryRule | null
  onCancel: () => void
  onSubmit: (payload: CreateSalaryRuleRequest, id?: number) => Promise<boolean>
}

export type { SalaryRuleFormValues, SalaryRuleFormModalProps }
