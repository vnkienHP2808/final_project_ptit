import dayjs from 'dayjs'
import type { Tone } from '@/shared/design-system'
import type { PurchaseOrderPaymentStatus, PurchaseOrderStatus } from '@/shared/types/purchase-order.type'

// Giữ nhãn cũ của trang (khác STATUS_MAP 'purchase' của thư viện: "Chưa trả", "Hoàn tất"...), màu đổi sang tone của Badge
const PURCHASE_ORDER_STATUS_META: Record<PurchaseOrderStatus, { label: string; tone: Tone }> = {
  DRAFT: { label: 'Nháp', tone: 'neutral' },
  COMPLETED: { label: 'Hoàn tất', tone: 'success' },
  CANCELLED: { label: 'Đã hủy', tone: 'danger' }
}

const PURCHASE_ORDER_PAYMENT_STATUS_META: Record<PurchaseOrderPaymentStatus, { label: string; tone: Tone }> = {
  UNPAID: { label: 'Chưa trả', tone: 'danger' },
  PARTIAL: { label: 'Trả một phần', tone: 'warning' },
  PAID: { label: 'Đã trả đủ', tone: 'success' }
}

// API trả ngày dạng "YYYY-MM-DD": đọc theo giờ máy (dayjs) rồi mới đưa vào DateText,
// tránh new Date() hiểu là 00:00 UTC và lùi một ngày ở múi giờ âm
const toPurchaseOrderDate = (value?: string | null) => (value ? dayjs(value).toDate() : null)

const formatPurchaseQuantity = (value: number) =>
  new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 3 }).format(Number(value))

const formatPurchaseRate = (value: number) =>
  `${new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 }).format(Number(value))}%`

export {
  PURCHASE_ORDER_STATUS_META,
  PURCHASE_ORDER_PAYMENT_STATUS_META,
  toPurchaseOrderDate,
  formatPurchaseQuantity,
  formatPurchaseRate
}
