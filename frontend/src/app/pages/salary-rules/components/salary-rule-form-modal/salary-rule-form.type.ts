import type { Dayjs } from 'dayjs'
import type { CreateSalaryRuleRequest, SalaryRule, SalaryRuleKey } from '@/shared/types/salary-rule.type'

interface SalaryRuleFormValues {
  ruleKey: SalaryRuleKey | null
  ruleValue: number | null
  effectiveFrom: Dayjs | null
  effectiveTo: Dayjs | null
  description: string
}

interface SalaryRuleFormModalProps {
  open: boolean
  rule: SalaryRule | null
  onCancel: () => void
  onSubmit: (payload: CreateSalaryRuleRequest, id?: number) => Promise<boolean>
}

/** Ô số và ô ngày cho null cả khi trống lẫn khi gõ sai: câu lỗi của chữ gõ sai lưu theo tên ô để chặn lưu */
type SalaryRuleInputField = 'ruleValue' | 'effectiveFrom' | 'effectiveTo'
type SalaryRuleInputErrors = Partial<Record<SalaryRuleInputField, string>>

export type { SalaryRuleFormValues, SalaryRuleFormModalProps, SalaryRuleInputField, SalaryRuleInputErrors }
