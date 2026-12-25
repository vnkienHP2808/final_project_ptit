import dayjs from 'dayjs'
import type { StocktakeStatus } from '@/shared/types/stocktake.type'

// Màu trạng thái lấy từ StatusBadge kind='stocktake'; ở đây chỉ giữ nhãn cho bộ lọc và tiêu đề hộp từ chối
const STOCKTAKE_STATUS_META: Record<StocktakeStatus, { label: string }> = {
  DRAFT: { label: 'Nháp' },
  PENDING_APPROVAL: { label: 'Chờ duyệt' },
  APPROVED: { label: 'Đã duyệt' },
  REJECTED: { label: 'Bị từ chối' }
}

const STOCKTAKE_STATUS_OPTIONS: { value: StocktakeStatus; label: string }[] = (
  Object.keys(STOCKTAKE_STATUS_META) as StocktakeStatus[]
).map((status) => ({ value: status, label: STOCKTAKE_STATUS_META[status].label }))

// Ngày yyyy-MM-dd đọc theo giờ máy bằng dayjs, tránh lệch ngày khi new Date() hiểu chuỗi là giờ UTC
const formatStocktakeDate = (value: string) => dayjs(value).format('DD/MM/YYYY')

const formatStocktakeQuantity = (value: number | null | undefined) => {
  if (value === null || value === undefined) return '—'
  return Number(value).toLocaleString('vi-VN', { maximumFractionDigits: 3 })
}

// Chênh lệch dương (thừa) xanh, âm (thiếu) đỏ theo token tiền của design system
const getDifferenceTone = (value: number | null | undefined) => {
  if (value === null || value === undefined || Number(value) === 0) return 'text-text-muted'
  return Number(value) > 0 ? 'text-[color:var(--money-positive)]' : 'text-[color:var(--money-negative)]'
}

const isEditableStatus = (status: StocktakeStatus) => status === 'DRAFT' || status === 'REJECTED'

export {
  STOCKTAKE_STATUS_META,
  STOCKTAKE_STATUS_OPTIONS,
  formatStocktakeDate,
  formatStocktakeQuantity,
  getDifferenceTone,
  isEditableStatus
}
