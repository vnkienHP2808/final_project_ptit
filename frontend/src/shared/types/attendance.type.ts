// Kiểu dữ liệu chấm công khớp với DTO backend (AttendanceTableResponse, AttendanceUpsertItem...)

export type AttendanceStatus = 'PRESENT' | 'ABSENT' | 'LEAVE' | 'HOLIDAY'
export type AttendanceDayType = 'NORMAL' | 'WEEKLY_REST' | 'HOLIDAY'
export type DayOfWeekCode = 'MONDAY' | 'TUESDAY' | 'WEDNESDAY' | 'THURSDAY' | 'FRIDAY' | 'SATURDAY' | 'SUNDAY'

export interface AttendanceHoliday {
  date: string // yyyy-MM-dd
  name: string
}

export interface AttendanceCell {
  date: string // yyyy-MM-dd
  workAmount: number | null
  otHours: number | null
  status: AttendanceStatus | null
  checkIn: string | null
  checkOut: string | null
  lateMinutes: number
  earlyLeaveMinutes: number
  dayType: AttendanceDayType
}

export interface AttendanceRow {
  employeeId: number
  employeeCode: string
  fullName: string
  cells: AttendanceCell[]
  totalWork: number
  totalOt: number
  leaveDays: number
  absentDays: number
}

export interface AttendanceTable {
  month: string // yyyy-MM
  daysInMonth: number
  locked: boolean
  standardDays: number
  weeklyRestDays: DayOfWeekCode[]
  holidays: AttendanceHoliday[]
  rows: AttendanceRow[]
}

// Bản nháp chỉnh sửa phía FE cho một ô chưa lưu (trước khi gọi API lưu tay)
export interface AttendanceEdit {
  employeeCode: string
  workDate: string
  workAmount: number | null
  otHours: number | null
  status: AttendanceStatus | null
}

export type AttendanceCellPatch = Partial<Pick<AttendanceEdit, 'workAmount' | 'otHours' | 'status'>>

export interface AttendanceUpsertItem {
  employeeCode: string
  workDate: string // yyyy-MM-dd
  workAmount: number | null
  otHours: number | null
  status?: AttendanceStatus | null
  rowNumber?: number | null // chỉ dùng cho import
}

export interface AttendanceSaveRequest {
  month: string
  items: AttendanceUpsertItem[]
}

export interface AttendanceWeeklyRestRequest {
  weeklyRestDays: DayOfWeekCode[]
}

export interface AttendanceHolidayRequest {
  month: string
  holidays: AttendanceHoliday[]
}

export interface AttendanceStandardDaysRequest {
  month: string
  standardDays: number | null // null = tính lại theo nghỉ hằng tuần
}

export interface AttendanceImportErrorRow {
  rowNumber: number
  employeeCode: string | null
  workDate: string | null
  message: string
}

export interface AttendanceImportPreview {
  validRows: AttendanceUpsertItem[]
  errorRows: AttendanceImportErrorRow[]
  validCount: number
  errorCount: number
}

export interface AttendanceImportConfirmRequest {
  month: string
  rows: AttendanceUpsertItem[]
}

export interface AttendanceImportResult {
  importedCount: number
  skippedCount: number
  errors: AttendanceImportErrorRow[]
}
