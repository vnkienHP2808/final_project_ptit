// Tiện ích hiển thị cho trang chấm công — dùng chung cho bảng công và bảng lịch
import type { AttendanceCell, AttendanceStatus } from '@/shared/types/attendance.type'

interface AttendanceCellDisplay {
  bgClass: string
  borderClass: string
  label: string
  labelClass: string
}

interface AttendanceLegendItem {
  label: string
  swatchClass: string
}

const buildCellKey = (employeeCode: string, date: string) => `${employeeCode}|${date}`

const formatAttendanceNumber = (value: number) => value.toLocaleString('vi-VN')

// Chuẩn hoá để tìm kiếm không phân biệt dấu/hoa thường ("Nguyễn" khớp "nguyen")
const normalizeSearchText = (value: string) =>
  value
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .trim()

// Thứ tự ưu tiên màu: ngày lễ > phép > không phép > có công > nghỉ hằng tuần > bình thường.
// status là trạng thái hiệu lực (đã tính cả chỉnh sửa chưa lưu) để màu đổi ngay khi chọn loại ngày.
const resolveAttendanceCellDisplay = (
  cell: AttendanceCell,
  workAmount: number | null,
  status: AttendanceStatus | null = cell.status
): AttendanceCellDisplay => {
  if (cell.dayType === 'HOLIDAY') {
    return {
      bgClass: 'bg-violet-50',
      borderClass: 'border-violet-200',
      label: 'Lễ',
      labelClass: 'text-violet-700'
    }
  }
  if (status === 'LEAVE') {
    return { bgClass: 'bg-amber-50', borderClass: 'border-amber-200', label: 'Phép', labelClass: 'text-amber-700' }
  }
  if (status === 'ABSENT') {
    return {
      bgClass: 'bg-rose-50',
      borderClass: 'border-rose-200',
      label: 'Không phép',
      labelClass: 'text-rose-700'
    }
  }
  if (workAmount !== null && workAmount > 0) {
    // công trên ngày nghỉ hằng tuần là làm thêm (quy đổi 8 giờ/công vào tổng OT)
    if (cell.dayType === 'WEEKLY_REST') {
      return {
        bgClass: 'bg-orange-50',
        borderClass: 'border-orange-200',
        label: 'Làm thêm ngày nghỉ',
        labelClass: 'text-orange-600'
      }
    }
    return { bgClass: 'bg-emerald-50', borderClass: 'border-emerald-200', label: '', labelClass: 'text-slate-500' }
  }
  if (cell.dayType === 'WEEKLY_REST') {
    return {
      bgClass: 'bg-slate-100',
      borderClass: 'border-slate-200',
      label: 'Nghỉ hằng tuần',
      labelClass: 'text-slate-500'
    }
  }
  return { bgClass: 'bg-white', borderClass: 'border-slate-200', label: '', labelClass: 'text-slate-500' }
}

const ATTENDANCE_LEGEND: AttendanceLegendItem[] = [
  { label: 'Có công', swatchClass: 'border-emerald-200 bg-emerald-50' },
  { label: 'Phép', swatchClass: 'border-amber-200 bg-amber-50' },
  { label: 'Không phép', swatchClass: 'border-rose-200 bg-rose-50' },
  { label: 'Ngày lễ', swatchClass: 'border-violet-200 bg-violet-50' },
  { label: 'Nghỉ hằng tuần', swatchClass: 'border-slate-200 bg-slate-100' },
  { label: 'Làm thêm ngày nghỉ', swatchClass: 'border-orange-200 bg-orange-50' },
  { label: 'Ô chưa lưu', swatchClass: 'border-amber-400 bg-white ring-1 ring-amber-400' }
]

export { ATTENDANCE_LEGEND, buildCellKey, formatAttendanceNumber, normalizeSearchText, resolveAttendanceCellDisplay }
export type { AttendanceCellDisplay, AttendanceLegendItem }
