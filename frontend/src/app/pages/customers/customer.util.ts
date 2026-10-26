import dayjs from 'dayjs'
import type { CustomerGroup, InvoicePaymentMethod, InvoiceStatus, InvoiceType } from '@/shared/types/customer.type'

const CUSTOMER_GROUP_META: Record<CustomerGroup, { label: string; color: string }> = {
  RETAIL: { label: 'Bán lẻ', color: 'default' },
  WHOLESALE: { label: 'Bán buôn', color: 'blue' },
  VIP: { label: 'VIP', color: 'gold' }
}

const INVOICE_TYPE_META: Record<InvoiceType, { label: string; color: string }> = {
  SALE: { label: 'Bán hàng', color: 'blue' },
  RETURN: { label: 'Trả hàng', color: 'orange' }
}

const INVOICE_STATUS_META: Record<InvoiceStatus, { label: string; color: string }> = {
  DRAFT: { label: 'Nháp', color: 'default' },
  COMPLETED: { label: 'Hoàn tất', color: 'success' },
  CANCELLED: { label: 'Đã hủy', color: 'error' }
}

const INVOICE_PAYMENT_META: Record<InvoicePaymentMethod, string> = {
  CASH: 'Tiền mặt',
  TRANSFER: 'Chuyển khoản'
}

const formatCustomerDate = (value?: string | null) => (value ? dayjs(value).format('DD/MM/YYYY HH:mm') : '—')

const formatDiscountRate = (value?: number | null) =>
  value === null || value === undefined
    ? '—'
    : `${new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 }).format(value)}%`

export {
  CUSTOMER_GROUP_META,
  INVOICE_TYPE_META,
  INVOICE_STATUS_META,
  INVOICE_PAYMENT_META,
  formatCustomerDate,
  formatDiscountRate
}
