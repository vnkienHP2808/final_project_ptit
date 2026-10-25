import type { DayOfWeekCode } from '@/shared/types/attendance.type'

// Thứ tự từ thứ 2 đến chủ nhật để hiển thị cho gọn
const DAY_OF_WEEK_OPTIONS: { value: DayOfWeekCode; label: string }[] = [
  { value: 'MONDAY', label: 'Thứ 2' },
  { value: 'TUESDAY', label: 'Thứ 3' },
  { value: 'WEDNESDAY', label: 'Thứ 4' },
  { value: 'THURSDAY', label: 'Thứ 5' },
  { value: 'FRIDAY', label: 'Thứ 6' },
  { value: 'SATURDAY', label: 'Thứ 7' },
  { value: 'SUNDAY', label: 'Chủ nhật' }
]

// dayjs().day() trả 0 = chủ nhật, 1 = thứ 2 ... 6 = thứ 7
const WEEKDAY_CODES_BY_JS_DAY: DayOfWeekCode[] = [
  'SUNDAY',
  'MONDAY',
  'TUESDAY',
  'WEDNESDAY',
  'THURSDAY',
  'FRIDAY',
  'SATURDAY'
]

const WEEKDAY_SHORT_LABELS = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7']

// Tăng ca tối đa mỗi ngày thường theo luật lao động
const OT_DAILY_LIMIT_HOURS = 4

// Ngày nghỉ hằng tuần / ngày lễ: làm thêm tối đa 8 giờ (tương đương 1 ngày công)
const OT_NON_WORKING_DAY_LIMIT_HOURS = 8

const dayOfWeekLabel = (code: DayOfWeekCode) => DAY_OF_WEEK_OPTIONS.find((item) => item.value === code)?.label ?? code

export {
  DAY_OF_WEEK_OPTIONS,
  OT_DAILY_LIMIT_HOURS,
  OT_NON_WORKING_DAY_LIMIT_HOURS,
  WEEKDAY_CODES_BY_JS_DAY,
  WEEKDAY_SHORT_LABELS,
  dayOfWeekLabel
}
