import type { Tone } from '@/shared/design-system'
import type { CustomerGroup, InvoicePaymentMethod, InvoiceStatus, InvoiceType } from '@/shared/types/customer.type'

// tone theo bảng màu trạng thái của design system (thay cho tên màu của Ant Design trước đây)
const CUSTOMER_GROUP_META: Record<CustomerGroup, { label: string; tone: Tone }> = {
  RETAIL: { label: 'Bán lẻ', tone: 'neutral' },
  WHOLESALE: { label: 'Bán buôn', tone: 'info' },
  VIP: { label: 'VIP', tone: 'warning' }
}

const INVOICE_TYPE_META: Record<InvoiceType, { label: string; tone: Tone }> = {
  SALE: { label: 'Bán hàng', tone: 'info' },
  RETURN: { label: 'Trả hàng', tone: 'attention' }
}

// Nhãn riêng của trang (DRAFT = "Nháp"), truyền vào StatusBadge qua prop label để không đổi câu chữ
const INVOICE_STATUS_META: Record<InvoiceStatus, { label: string }> = {
  DRAFT: { label: 'Nháp' },
  COMPLETED: { label: 'Hoàn tất' },
  CANCELLED: { label: 'Đã hủy' }
}

const INVOICE_PAYMENT_META: Record<InvoicePaymentMethod, string> = {
  CASH: 'Tiền mặt',
  TRANSFER: 'Chuyển khoản'
}

const formatDiscountRate = (value?: number | null) =>
  value === null || value === undefined
    ? '—'
    : `${new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 }).format(value)}%`

export { CUSTOMER_GROUP_META, INVOICE_TYPE_META, INVOICE_STATUS_META, INVOICE_PAYMENT_META, formatDiscountRate }
