import { Flex } from 'antd'
import { UnorderedListOutlined } from '@ant-design/icons'
import type { SalaryRuleType } from '@/shared/types/salary-rule.type'
import { SALARY_RULE_TYPES, SALARY_RULE_TYPE_META } from '../../salary-rule.constant'
import SALARY_RULE_TYPE_ICONS from '../salary-rule-type-icon'

interface SalaryRuleTypeFilterProps {
  value: SalaryRuleType | null
  total: number
  counts: Record<SalaryRuleType, number>
  onChange: (type: SalaryRuleType | null) => void
}

const SalaryRuleTypeFilter = ({ value, total, counts, onChange }: SalaryRuleTypeFilterProps) => {
  const chipClassName = (isActive: boolean) =>
    `inline-flex shrink-0 cursor-pointer items-center gap-2 rounded-full border px-3.5 py-1.5 text-[13px] font-medium transition-colors ${
      isActive
        ? 'border-blue-600 bg-blue-600 text-white shadow-sm shadow-blue-200'
        : 'border-slate-200 bg-white text-slate-600 hover:border-blue-300 hover:text-blue-600'
    }`

  return (
    <Flex gap={8} wrap>
      <button type='button' className={chipClassName(value === null)} onClick={() => onChange(null)}>
        <UnorderedListOutlined />
        Tất cả
        <span
          className={`rounded-full px-1.5 py-0.5 text-[11px] leading-none ${
            value === null ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-500'
          }`}
        >
          {total}
        </span>
      </button>

      {SALARY_RULE_TYPES.map((type) => {
        const meta = SALARY_RULE_TYPE_META[type]
        const isActive = value === type
        return (
          <button key={type} type='button' className={chipClassName(isActive)} onClick={() => onChange(type)}>
            {SALARY_RULE_TYPE_ICONS[type]}
            {meta.label}
            <span
              className={`rounded-full px-1.5 py-0.5 text-[11px] leading-none ${
                isActive ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-500'
              }`}
            >
              {counts[type]}
            </span>
          </button>
        )
      })}
    </Flex>
  )
}

export default SalaryRuleTypeFilter
