import dayjs from 'dayjs'
import type { InvoicePaymentMethod, InvoiceStatus, InvoiceType } from '@/shared/types/invoice.type'

const INVOICE_STATUS_META: Record<InvoiceStatus, { label: string; color: string }> = {
  DRAFT: { label: 'Chờ thanh toán', color: 'gold' },
  COMPLETED: { label: 'Hoàn tất', color: 'green' },
  CANCELLED: { label: 'Đã hủy', color: 'red' }
}

const INVOICE_PAYMENT_META: Record<InvoicePaymentMethod, { label: string; color: string }> = {
  CASH: { label: 'Tiền mặt', color: 'blue' },
  TRANSFER: { label: 'Chuyển khoản', color: 'purple' }
}

const INVOICE_TYPE_LABELS: Record<InvoiceType, string> = {
  SALE: 'Bán hàng',
  RETURN: 'Trả hàng'
}

const formatInvoiceDateTime = (value: string) => dayjs(value).format('DD/MM/YYYY HH:mm')

// Hạn QR là 10 phút kể từ lúc tạo; trả về số giây còn lại (âm = đã hết hạn)
const getRemainingSeconds = (expiresAt: string) => dayjs(expiresAt).diff(dayjs(), 'second')

export { INVOICE_STATUS_META, INVOICE_PAYMENT_META, INVOICE_TYPE_LABELS, formatInvoiceDateTime, getRemainingSeconds }
