import type { Tone } from '@/shared/design-system'
import type { SalaryRuleKey, SalaryRuleType, SalaryRuleUnit } from '@/shared/types/salary-rule.type'

interface SalaryRuleTypeMeta {
  label: string
  tone: Tone
  description: string
}

interface SalaryRuleKeyMeta {
  type: SalaryRuleType
  unit: SalaryRuleUnit
  label: string
}

const SALARY_RULE_TYPES: SalaryRuleType[] = ['MINIMUM_WAGE', 'INSURANCE', 'TAX', 'OVERTIME', 'WORK']

const SALARY_RULE_TYPE_META: Record<SalaryRuleType, SalaryRuleTypeMeta> = {
  MINIMUM_WAGE: {
    label: 'Lương tối thiểu vùng',
    tone: 'info',
    description: 'Mức sàn lương theo từng vùng kinh tế'
  },
  INSURANCE: {
    label: 'Bảo hiểm',
    tone: 'neutral',
    description: 'Tỷ lệ đóng, sàn và trần đóng bảo hiểm'
  },
  TAX: {
    label: 'Thuế TNCN',
    tone: 'warning',
    description: 'Giảm trừ gia cảnh và các tỷ lệ khấu trừ thuế'
  },
  OVERTIME: {
    label: 'Làm thêm giờ',
    tone: 'attention',
    description: 'Hệ số nhân cho giờ làm thêm'
  },
  WORK: {
    label: 'Thời gian làm việc',
    tone: 'success',
    description: 'Số giờ công chuẩn trong ngày'
  }
}

const SALARY_RULE_UNIT_LABELS: Record<SalaryRuleUnit, string> = {
  VND: 'đồng',
  RATE: '%',
  MULTIPLIER: 'lần',
  DAYS: 'ngày',
  HOURS: 'giờ'
}

// Nhãn lấy theo SalaryRuleKey của backend để form tạo mới dễ đọc
const SALARY_RULE_KEY_META: Record<SalaryRuleKey, SalaryRuleKeyMeta> = {
  MINIMUM_WAGE_I: { type: 'MINIMUM_WAGE', unit: 'VND', label: 'Lương tối thiểu vùng I' },
  MINIMUM_WAGE_II: { type: 'MINIMUM_WAGE', unit: 'VND', label: 'Lương tối thiểu vùng II' },
  MINIMUM_WAGE_III: { type: 'MINIMUM_WAGE', unit: 'VND', label: 'Lương tối thiểu vùng III' },
  MINIMUM_WAGE_IV: { type: 'MINIMUM_WAGE', unit: 'VND', label: 'Lương tối thiểu vùng IV' },
  INSURANCE_BHXH_BHYT_RATE: { type: 'INSURANCE', unit: 'RATE', label: 'Tỷ lệ NLĐ đóng BHXH + BHYT' },
  INSURANCE_BHTN_RATE: { type: 'INSURANCE', unit: 'RATE', label: 'Tỷ lệ NLĐ đóng BHTN' },
  INSURANCE_FLOOR: { type: 'INSURANCE', unit: 'VND', label: 'Sàn lương đóng bảo hiểm' },
  INSURANCE_BHXH_BHYT_CAP: { type: 'INSURANCE', unit: 'VND', label: 'Trần lương đóng BHXH + BHYT' },
  INSURANCE_BHTN_CAP_MULTIPLIER: {
    type: 'INSURANCE',
    unit: 'MULTIPLIER',
    label: 'Số lần lương tối thiểu vùng làm trần BHTN'
  },
  INSURANCE_UNPAID_DAYS_NO_INSURANCE: {
    type: 'INSURANCE',
    unit: 'DAYS',
    label: 'Số ngày nghỉ không lương thì tháng đó không đóng BH'
  },
  TAX_SELF_DEDUCTION: { type: 'TAX', unit: 'VND', label: 'Giảm trừ gia cảnh bản thân' },
  TAX_DEPENDENT_DEDUCTION: { type: 'TAX', unit: 'VND', label: 'Giảm trừ gia cảnh mỗi người phụ thuộc' },
  TAX_PROBATION_THRESHOLD: { type: 'TAX', unit: 'VND', label: 'Ngưỡng chi trả khấu trừ thuế thử việc' },
  TAX_PROBATION_RATE: { type: 'TAX', unit: 'RATE', label: 'Tỷ lệ khấu trừ thuế thử việc' },
  TAX_MAX_OTHER_DEDUCTION_RATE: { type: 'TAX', unit: 'RATE', label: 'Tỷ lệ khấu trừ khác tối đa' },
  OVERTIME_NORMAL_RATE: { type: 'OVERTIME', unit: 'MULTIPLIER', label: 'Hệ số làm thêm ngày thường' },
  OVERTIME_WEEKLY_REST_RATE: { type: 'OVERTIME', unit: 'MULTIPLIER', label: 'Hệ số làm thêm ngày nghỉ hằng tuần' },
  OVERTIME_HOLIDAY_RATE: { type: 'OVERTIME', unit: 'MULTIPLIER', label: 'Hệ số làm thêm ngày lễ' },
  WORK_HOURS_PER_DAY: { type: 'WORK', unit: 'HOURS', label: 'Số giờ của một ngày công' }
}

interface SalaryRuleKeyOption {
  value: SalaryRuleKey
  label: string
}

// Danh sách phẳng, xếp theo thứ tự nhóm để ô chọn mã gom các mã cùng nhóm cạnh nhau
const SALARY_RULE_KEY_OPTIONS: SalaryRuleKeyOption[] = SALARY_RULE_TYPES.flatMap((type) =>
  (Object.keys(SALARY_RULE_KEY_META) as SalaryRuleKey[])
    .filter((key) => SALARY_RULE_KEY_META[key].type === type)
    .map((key) => ({ value: key, label: SALARY_RULE_KEY_META[key].label }))
)

export {
  SALARY_RULE_TYPES,
  SALARY_RULE_TYPE_META,
  SALARY_RULE_KEY_META,
  SALARY_RULE_KEY_OPTIONS,
  SALARY_RULE_UNIT_LABELS
}
export type { SalaryRuleTypeMeta, SalaryRuleKeyMeta, SalaryRuleKeyOption }
