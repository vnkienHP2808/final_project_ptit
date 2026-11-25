// Tiện ích hiển thị cho trang chấm công — dùng chung cho bảng công và bảng lịch
import type { AttendanceCell, AttendanceStatus } from '@/shared/types/attendance.type'

interface AttendanceCellDisplay {
  label: string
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

// Nhãn trạng thái của một ô (màu ô do trang chấm công tự chọn theo token design system).
// Thứ tự ưu tiên: ngày lễ > phép > không phép > làm thêm ngày nghỉ > có công > nghỉ hằng tuần > bình thường.
// status là trạng thái hiệu lực (đã tính cả chỉnh sửa chưa lưu) để nhãn đổi ngay khi chọn loại ngày.
const resolveAttendanceCellDisplay = (
  cell: AttendanceCell,
  workAmount: number | null,
  status: AttendanceStatus | null = cell.status
): AttendanceCellDisplay => {
  if (cell.dayType === 'HOLIDAY') return { label: 'Lễ' }
  if (status === 'LEAVE') return { label: 'Phép' }
  if (status === 'ABSENT') return { label: 'Không phép' }
  if (workAmount !== null && workAmount > 0) {
    // công trên ngày nghỉ hằng tuần là làm thêm (quy đổi 8 giờ/công vào tổng OT)
    return { label: cell.dayType === 'WEEKLY_REST' ? 'Làm thêm ngày nghỉ' : '' }
  }
  if (cell.dayType === 'WEEKLY_REST') return { label: 'Nghỉ hằng tuần' }
  return { label: '' }
}

export { buildCellKey, formatAttendanceNumber, normalizeSearchText, resolveAttendanceCellDisplay }
export type { AttendanceCellDisplay }
