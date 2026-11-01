// Màu ô chấm công theo token design system và lỗi nhập ô số của trang Chấm công.
// Nhãn ô ("Lễ", "Phép"…) vẫn lấy từ resolveAttendanceCellDisplay trong shared/utils/attendance.util.
import dayjs from 'dayjs'
import type { AttendanceCell, AttendanceStatus } from '@/shared/types/attendance.type'

export type AttendanceDayTone = 'holiday' | 'leave' | 'absent' | 'rest-work' | 'work' | 'rest' | 'normal'

// Cùng thứ tự ưu tiên với resolveAttendanceCellDisplay: ngày lễ > phép > không phép > có công > nghỉ hằng tuần > bình thường
export const resolveDayTone = (
  cell: AttendanceCell,
  workAmount: number | null,
  status: AttendanceStatus | null
): AttendanceDayTone => {
  if (cell.dayType === 'HOLIDAY') return 'holiday'
  if (status === 'LEAVE') return 'leave'
  if (status === 'ABSENT') return 'absent'
  if (workAmount !== null && workAmount > 0) return cell.dayType === 'WEEKLY_REST' ? 'rest-work' : 'work'
  if (cell.dayType === 'WEEKLY_REST') return 'rest'
  return 'normal'
}

export const DAY_TONE_CLASSES: Record<AttendanceDayTone, { cell: string; label: string }> = {
  holiday: { cell: 'border-cyan-200 bg-cyan-50', label: 'text-cyan-700' },
  leave: { cell: 'border-status-warning-border bg-status-warning-bg', label: 'text-status-warning-fg' },
  absent: { cell: 'border-status-danger-border bg-status-danger-bg', label: 'text-status-danger-fg' },
  'rest-work': { cell: 'border-status-attention-border bg-status-attention-bg', label: 'text-status-attention-fg' },
  work: { cell: 'border-status-success-border bg-status-success-bg', label: 'text-text-muted' },
  rest: { cell: 'border-border-default bg-surface-sunken', label: 'text-text-muted' },
  normal: { cell: 'border-border-default bg-surface-card', label: 'text-text-muted' }
}

// Viền ô: lỗi nhập > chưa lưu > hôm nay
export const DIRTY_RING = 'ring-2 ring-amber-500'
export const ERROR_RING = 'ring-2 ring-red-500'
export const TODAY_RING = 'ring-2 ring-blue-300'

// Chú thích màu, cùng nhãn với ATTENDANCE_LEGEND cũ
export const ATTENDANCE_LEGEND_ITEMS: { label: string; swatchClass: string }[] = [
  { label: 'Có công', swatchClass: DAY_TONE_CLASSES.work.cell },
  { label: 'Phép', swatchClass: DAY_TONE_CLASSES.leave.cell },
  { label: 'Không phép', swatchClass: DAY_TONE_CLASSES.absent.cell },
  { label: 'Ngày lễ', swatchClass: DAY_TONE_CLASSES.holiday.cell },
  { label: 'Nghỉ hằng tuần', swatchClass: DAY_TONE_CLASSES.rest.cell },
  { label: 'Làm thêm ngày nghỉ', swatchClass: DAY_TONE_CLASSES['rest-work'].cell },
  { label: 'Ô chưa lưu', swatchClass: `border-amber-500 bg-surface-card ${DIRTY_RING}` }
]

// Ô số đang gõ sai (NumberInput trả null cho cả ô trống lẫn chữ sai): giữ câu lỗi để chặn lưu
export type AttendanceField = 'work' | 'ot'

export interface AttendanceFieldError {
  employeeCode: string
  workDate: string
  field: AttendanceField
  message: string
}

export type AttendanceFieldErrors = Record<string, AttendanceFieldError>

export const buildFieldKey = (cellKey: string, field: AttendanceField) => `${cellKey}|${field}`

export const FIELD_LABELS: Record<AttendanceField, string> = { work: 'Công', ot: 'OT' }

export const describeFieldError = (error: AttendanceFieldError) =>
  `${error.employeeCode} · ${dayjs(error.workDate).format('DD/MM/YYYY')} · ${FIELD_LABELS[error.field]}: ${error.message}`
