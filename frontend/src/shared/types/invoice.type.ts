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
  requestedQuantity: number
  availableStock: number
}

// GET /invoices/{id} – chi tiết hóa đơn để xem lại / in lại bill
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
  paymentMethod: InvoicePaymentMethod
  status: InvoiceStatus
  createdAt: string
  createdByName: string | null
  items: InvoiceItemDetail[]
  stockWarnings: InvoiceStockWarning[]
}

export type { InvoiceType, InvoiceStatus, InvoicePaymentMethod, InvoiceItemDetail, InvoiceStockWarning, InvoiceDetail }
