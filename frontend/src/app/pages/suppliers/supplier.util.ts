import type { Tone } from '@/shared/design-system'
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

// Nhãn giữ nguyên như trước; màu Ant Design cũ đổi sang tông của design system
const SUPPLIER_STATUS_META: Record<SupplierStatus, { label: string; tone: Tone }> = {
  ACTIVE: { label: 'Đang hợp tác', tone: 'success' },
  INACTIVE: { label: 'Đã khóa', tone: 'neutral' }
}

const SUPPLIER_PAYMENT_METHOD_META: Record<SupplierPaymentMethod, string> = {
  CASH: 'Tiền mặt',
  TRANSFER: 'Chuyển khoản'
}

const SUPPLIER_PAYMENT_KIND_META: Record<SupplierPaymentKind, { label: string; tone: Tone }> = {
  ORDER: { label: 'Trả phiếu nhập', tone: 'info' },
  OPENING: { label: 'Trả nợ đầu kỳ', tone: 'ai' }
}

// Trạng thái phiếu nhập (vòng đời). STATUS_MAP 'purchase' không có COMPLETED nên giữ tông riêng ở đây
const SUPPLIER_PO_STATUS_META: Record<SupplierPurchaseOrderStatus, { label: string; tone: Tone }> = {
  DRAFT: { label: 'Nháp', tone: 'neutral' },
  COMPLETED: { label: 'Hoàn tất', tone: 'success' },
  CANCELLED: { label: 'Đã hủy', tone: 'danger' }
}

// Trạng thái thanh toán: tông lấy từ StatusBadge kind='purchase', nhãn giữ chữ cũ của trang
const SUPPLIER_PAYMENT_STATUS_META: Record<SupplierPaymentStatus, { label: string }> = {
  UNPAID: { label: 'Chưa trả' },
  PARTIAL: { label: 'Trả một phần' },
  PAID: { label: 'Đã trả đủ' }
}

export {
  PAYMENT_TERM_META,
  SUPPLIER_STATUS_META,
  SUPPLIER_PAYMENT_METHOD_META,
  SUPPLIER_PAYMENT_KIND_META,
  SUPPLIER_PO_STATUS_META,
  SUPPLIER_PAYMENT_STATUS_META
}
