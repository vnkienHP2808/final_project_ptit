import { SegmentedControl } from '@/shared/design-system'
import type { SalaryRuleType } from '@/shared/types/salary-rule.type'
import { SALARY_RULE_TYPES, SALARY_RULE_TYPE_META } from '../../salary-rule.constant'
import SALARY_RULE_TYPE_ICONS from '../salary-rule-type-icon'

interface SalaryRuleTypeFilterProps {
  value: SalaryRuleType | null
  total: number
  counts: Record<SalaryRuleType, number>
  onChange: (type: SalaryRuleType | null) => void
}

// SegmentedControl cần giá trị chuỗi: dùng 'ALL' cho lựa chọn "Tất cả" (null trong hook)
const ALL = 'ALL'

const SalaryRuleTypeFilter = ({ value, total, counts, onChange }: SalaryRuleTypeFilterProps) => (
  <div className='max-w-full overflow-x-auto'>
    <SegmentedControl
      ariaLabel='Lọc theo nhóm quy tắc'
      value={value ?? ALL}
      onChange={(next) => onChange(next === ALL ? null : (next as SalaryRuleType))}
      options={[
        { value: ALL, label: 'Tất cả', icon: 'unordered-list', count: total },
        ...SALARY_RULE_TYPES.map((type) => ({
          value: type,
          label: SALARY_RULE_TYPE_META[type].label,
          icon: SALARY_RULE_TYPE_ICONS[type],
          count: counts[type]
        }))
      ]}
    />
  </div>
)

export default SalaryRuleTypeFilter
