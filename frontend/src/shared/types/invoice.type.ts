// Khớp với DTO của backend cho module 07-invoices
type InvoiceType = 'SALE' | 'RETURN'
type InvoiceStatus = 'DRAFT' | 'COMPLETED' | 'CANCELLED'
type InvoicePaymentMethod = 'CASH' | 'TRANSFER'

interface InvoiceItemDetail {
  id: number
  /** Dòng hóa đơn gốc khi đây là dòng của phiếu trả hàng */
  originalInvoiceItemId: number | null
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
  /** Hóa đơn bán bị trả (chỉ có ở phiếu trả hàng) */
  originalInvoiceId: number | null
  originalInvoiceCode: string | null
  returnReason: string | null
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

// GET /invoices/{id}/returnable - một dòng còn có thể trả của hóa đơn bán
interface ReturnableItem {
  invoiceItemId: number
  variantId: number | null
  sku: string | null
  variantName: string | null
  unitName: string | null
  unitPrice: number
  discountRate: number
  taxRate: number
  soldQuantity: number
  returnedQuantity: number
  returnableQuantity: number
  /** Tiền tối đa có thể hoàn cho phần còn lại */
  maxRefundAmount: number
}

interface ReturnableInvoice {
  invoiceId: number
  code: string
  customerId: number | null
  customerName: string
  warehouseId: number | null
  warehouseName: string | null
  items: ReturnableItem[]
}

interface ReturnItemRequest {
  invoiceItemId: number
  quantity: number
}

interface CreateInvoiceReturnRequest {
  originalInvoiceId: number
  /** Tối đa 500 ký tự */
  reason?: string | null
  items: ReturnItemRequest[]
}

interface InvoiceListFilters {
  from?: string
  to?: string
  customerId?: number
  paymentMethod?: InvoicePaymentMethod
  type?: InvoiceType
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
  ReturnableItem,
  ReturnableInvoice,
  ReturnItemRequest,
  CreateInvoiceReturnRequest,
  InvoiceListFilters
}
