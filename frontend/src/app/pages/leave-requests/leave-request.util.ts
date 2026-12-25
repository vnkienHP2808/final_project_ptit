import type { Tone } from '@/shared/design-system'
import type { LeaveStatus, LeaveType } from '@/shared/types/leave-request.type'

const LEAVE_TYPE_META: Record<LeaveType, { label: string; tone: Tone }> = {
  ANNUAL: { label: 'Phép năm', tone: 'info' },
  UNPAID: { label: 'Không lương', tone: 'neutral' },
  SICK: { label: 'Ốm đau', tone: 'attention' },
  MATERNITY: { label: 'Thai sản', tone: 'ai' }
}

// Nhãn trạng thái của trang; StatusBadge kind='leave' dùng đúng các nhãn này
const STATUS_META: Record<LeaveStatus, { label: string }> = {
  PENDING: { label: 'Chờ duyệt' },
  APPROVED: { label: 'Đã duyệt' },
  REJECTED: { label: 'Từ chối' }
}

const leaveTypeOptions = Object.entries(LEAVE_TYPE_META).map(([value, meta]) => ({
  value,
  label: meta.label
}))

const statusOptions = Object.entries(STATUS_META).map(([value, meta]) => ({ value, label: meta.label }))

// Ngày lưu ở backend là LocalDate (yyyy-MM-dd), cắt chuỗi để không lệch múi giờ
const formatDate = (value: string) => {
  const [year, month, day] = value.slice(0, 10).split('-')
  return `${day}/${month}/${year}`
}

const countDays = (startDate: string, endDate: string) => {
  const start = new Date(startDate.slice(0, 10))
  const end = new Date(endDate.slice(0, 10))
  return Math.floor((end.getTime() - start.getTime()) / 86400000) + 1
}

export { LEAVE_TYPE_META, STATUS_META, leaveTypeOptions, statusOptions, formatDate, countDays }
