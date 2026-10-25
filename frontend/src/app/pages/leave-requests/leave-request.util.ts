import type { LeaveStatus, LeaveType } from '@/shared/types/leave-request.type'

const LEAVE_TYPE_META: Record<LeaveType, { label: string; color: string }> = {
  ANNUAL: { label: 'Phép năm', color: 'blue' },
  UNPAID: { label: 'Không lương', color: 'default' },
  SICK: { label: 'Ốm đau', color: 'orange' },
  MATERNITY: { label: 'Thai sản', color: 'purple' }
}

const STATUS_META: Record<LeaveStatus, { label: string; color: string }> = {
  PENDING: { label: 'Chờ duyệt', color: 'gold' },
  APPROVED: { label: 'Đã duyệt', color: 'green' },
  REJECTED: { label: 'Từ chối', color: 'red' }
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

const getInitials = (name: string) =>
  name
    .split(' ')
    .filter(Boolean)
    .slice(-2)
    .map((part) => part[0]?.toUpperCase())
    .join('')

export { LEAVE_TYPE_META, STATUS_META, leaveTypeOptions, statusOptions, formatDate, countDays, getInitials }
