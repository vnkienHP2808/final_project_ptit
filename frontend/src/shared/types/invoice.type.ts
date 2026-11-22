// Khớp với DTO của backend cho module 07-invoices
type InvoiceType = 'SALE' | 'RETURN'
type InvoiceStatus = 'DRAFT' | 'COMPLETED' | 'CANCELLED'
type InvoicePaymentMethod = 'CASH' | 'TRANSFER'

interface InvoiceItemDetail {
  variantId: number
  sku: string
  variantName: string
  quantity: number
  unitPrice: number
  discountRate: number
  discountAmount: number
  taxRate: number
  taxAmount: number
  lineTotal: number
}

interface InvoiceStockWarning {
  variantId: number
  sku: string
  variantName: string
  availableStock: number
}

// GET /invoices/{id} - chi tiết hóa đơn để xem lại / in lại bill
interface InvoiceDetail {
  id: number
  code: string
  type: InvoiceType
  customerName: string | null
  customerPhone: string | null
  warehouseName: string
  subtotal: number
  discountAmount: number
  taxAmount: number
  totalAmount: number
  paymentMethod: InvoicePaymentMethod | null
  status: InvoiceStatus
  createdAt: string
  createdByName: string | null
  // điểm tích lũy hóa đơn này mang lại cho khách (0: khách lẻ, chưa hoàn tất, trả hàng)
  earnedPoints: number
  items: InvoiceItemDetail[]
  stockWarnings: InvoiceStockWarning[]
}

// GET /invoices - một dòng lịch sử bán hàng
interface InvoiceSummary {
  id: number
  code: string
  customerName: string
  customerPhone: string | null
  warehouseName: string
  type: InvoiceType
  paymentMethod: InvoicePaymentMethod | null
  subtotal: number
  discountAmount: number
  taxAmount: number
  totalAmount: number
  status: InvoiceStatus
  createdAt: string
  createdByName: string | null
}

interface InvoiceItemRequest {
  variantId: number
  quantity: number
  /** null = dùng chiết khấu mặc định theo nhóm khách hàng */
  discountRate?: number | null
}

interface CreateInvoiceRequest {
  customerId?: number | null
  warehouseId: number
  items: InvoiceItemRequest[]
}

// POST /invoices/transfer/init - thông tin QR chờ khách chuyển khoản
interface InitTransferResponse {
  invoiceId: number
  invoiceCode: string
  qrPayload: string
  amount: number
  totalAmount: number
  description: string
  expiresAt: string
  // Cảnh báo tồn kho tại lúc tạo phiếu (chỉ để hiển thị, không chặn tạo QR)
  stockWarnings?: InvoiceStockWarning[]
}

interface InvoiceListFilters {
  from?: string
  to?: string
  customerId?: number
  paymentMethod?: InvoicePaymentMethod
}

export type {
  InvoiceType,
  InvoiceStatus,
  InvoicePaymentMethod,
  InvoiceItemDetail,
  InvoiceStockWarning,
  InvoiceDetail,
  InvoiceSummary,
  InvoiceItemRequest,
  CreateInvoiceRequest,
  InitTransferResponse,
  InvoiceListFilters
}
