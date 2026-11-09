import dayjs from 'dayjs'
import type { Tone } from '@/shared/design-system'
import { formatCurrency, formatNumber } from '@/shared/utils/number.util'
import type { SalaryRule, SalaryRuleUnit } from '@/shared/types/salary-rule.type'

type SalaryRuleStatus = 'ACTIVE' | 'UPCOMING' | 'EXPIRED'

const SALARY_RULE_STATUS_META: Record<SalaryRuleStatus, { label: string; tone: Tone }> = {
  ACTIVE: { label: 'Đang hiệu lực', tone: 'success' },
  UPCOMING: { label: 'Sắp hiệu lực', tone: 'info' },
  EXPIRED: { label: 'Đã hết hiệu lực', tone: 'neutral' }
}

const getSalaryRuleStatus = (rule: SalaryRule): SalaryRuleStatus => {
  const today = dayjs().startOf('day')
  const from = dayjs(rule.effectiveFrom).startOf('day')
  if (from.isAfter(today)) return 'UPCOMING'

  const to = rule.effectiveTo ? dayjs(rule.effectiveTo).startOf('day') : null
  if (to && to.isBefore(today)) return 'EXPIRED'

  return 'ACTIVE'
}

const formatRuleDate = (value?: string | null) => {
  return value ? dayjs(value).format('DD/MM/YYYY') : null
}

const formatRuleValue = (value: number, unit: SalaryRuleUnit, withUnit = true) => {
  const numericValue = Number(value)

  switch (unit) {
    case 'VND':
      return withUnit ? formatCurrency(numericValue) : formatNumber(numericValue)
    case 'RATE': {
      const percent = numericValue * 100
      return `${formatNumber(percent)}${withUnit ? '%' : ''}`
    }
    case 'MULTIPLIER':
      return `${formatNumber(numericValue)}${withUnit ? ' lần' : ''}`
    case 'DAYS':
      return `${formatNumber(numericValue)}${withUnit ? ' ngày' : ''}`
    case 'HOURS':
      return `${formatNumber(numericValue)}${withUnit ? ' giờ' : ''}`
    default:
      return formatNumber(numericValue)
  }
}

export { getSalaryRuleStatus, SALARY_RULE_STATUS_META, formatRuleDate, formatRuleValue }
export type { SalaryRuleStatus }
