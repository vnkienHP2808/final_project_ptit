import dayjs from 'dayjs'
import type {
  PaymentTerm,
  SupplierPaymentKind,
  SupplierPaymentMethod,
  SupplierPaymentStatus,
  SupplierPurchaseOrderStatus,
  SupplierStatus
} from '@/shared/types/supplier.type'

const PAYMENT_TERM_META: Record<PaymentTerm, { label: string; description: string }> = {
  COD: { label: 'COD', description: 'Thanh toán khi nhận hàng' },
  NET_30: { label: 'NET 30', description: 'Công nợ 30 ngày' },
  NET_60: { label: 'NET 60', description: 'Công nợ 60 ngày' }
}

const SUPPLIER_STATUS_META: Record<SupplierStatus, { label: string; color: string }> = {
  ACTIVE: { label: 'Đang hợp tác', color: 'success' },
  INACTIVE: { label: 'Đã khóa', color: 'default' }
}

const SUPPLIER_PAYMENT_METHOD_META: Record<SupplierPaymentMethod, string> = {
  CASH: 'Tiền mặt',
  TRANSFER: 'Chuyển khoản'
}

const SUPPLIER_PAYMENT_KIND_META: Record<SupplierPaymentKind, { label: string; color: string }> = {
  ORDER: { label: 'Trả phiếu nhập', color: 'blue' },
  OPENING: { label: 'Trả nợ đầu kỳ', color: 'purple' }
}

const SUPPLIER_PO_STATUS_META: Record<SupplierPurchaseOrderStatus, { label: string; color: string }> = {
  DRAFT: { label: 'Nháp', color: 'default' },
  COMPLETED: { label: 'Hoàn tất', color: 'success' },
  CANCELLED: { label: 'Đã hủy', color: 'error' }
}

const SUPPLIER_PAYMENT_STATUS_META: Record<SupplierPaymentStatus, { label: string; color: string }> = {
  UNPAID: { label: 'Chưa trả', color: 'error' },
  PARTIAL: { label: 'Trả một phần', color: 'warning' },
  PAID: { label: 'Đã trả đủ', color: 'success' }
}

const formatSupplierDate = (value?: string | null) => (value ? dayjs(value).format('DD/MM/YYYY') : '—')

const formatSupplierDateTime = (value?: string | null) => (value ? dayjs(value).format('DD/MM/YYYY HH:mm') : '—')

export {
  PAYMENT_TERM_META,
  SUPPLIER_STATUS_META,
  SUPPLIER_PAYMENT_METHOD_META,
  SUPPLIER_PAYMENT_KIND_META,
  SUPPLIER_PO_STATUS_META,
  SUPPLIER_PAYMENT_STATUS_META,
  formatSupplierDate,
  formatSupplierDateTime
}
