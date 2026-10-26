import dayjs from 'dayjs'
import type { PurchaseOrderPaymentStatus, PurchaseOrderStatus } from '@/shared/types/purchase-order.type'

const PURCHASE_ORDER_STATUS_META: Record<PurchaseOrderStatus, { label: string; color: string }> = {
  DRAFT: { label: 'Nháp', color: 'default' },
  COMPLETED: { label: 'Hoàn tất', color: 'success' },
  CANCELLED: { label: 'Đã hủy', color: 'error' }
}

const PURCHASE_ORDER_PAYMENT_STATUS_META: Record<PurchaseOrderPaymentStatus, { label: string; color: string }> = {
  UNPAID: { label: 'Chưa trả', color: 'error' },
  PARTIAL: { label: 'Trả một phần', color: 'warning' },
  PAID: { label: 'Đã trả đủ', color: 'success' }
}

const formatPurchaseOrderDate = (value?: string | null) => (value ? dayjs(value).format('DD/MM/YYYY') : '—')

const formatPurchaseQuantity = (value: number) =>
  new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 3 }).format(Number(value))

const formatPurchaseRate = (value: number) =>
  `${new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 }).format(Number(value))}%`

export {
  PURCHASE_ORDER_STATUS_META,
  PURCHASE_ORDER_PAYMENT_STATUS_META,
  formatPurchaseOrderDate,
  formatPurchaseQuantity,
  formatPurchaseRate
}
