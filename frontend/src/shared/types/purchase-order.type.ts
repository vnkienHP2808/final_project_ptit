// Khớp với enums/DTO của backend cho module 06-purchase-orders
type PurchaseOrderStatus = 'DRAFT' | 'COMPLETED' | 'CANCELLED'
type PurchaseOrderPaymentStatus = 'UNPAID' | 'PARTIAL' | 'PAID'

interface PurchaseOrderListItem {
  id: number
  code: string
  nameSupplier: string
  nameWarehouse: string
  supplierInvoiceNo: string | null
  date: string
  dueDate: string | null
  paidAmount: number
  totalAmount: number
  paymentStatus: PurchaseOrderPaymentStatus
  status: PurchaseOrderStatus
}

interface PurchaseOrderItem {
  productName?: string
  variantName?: string
  variantId: number
  sku: string
  quantity: number
  unit: string
  unitCost: number
  taxRate: number
  taxAmount: number
  lineTotal: number
}

interface PurchaseOrderDetail {
  id: number
  code: string
  supplierName: string
  warehouseName: string
  supplierInvoiceNo: string | null
  date: string
  dueDate: string | null
  status: PurchaseOrderStatus
  subtotal: number
  taxAmount: number
  totalAmount: number
  note: string | null
  items: PurchaseOrderItem[]
}

interface ImportProductItemRequest {
  variantId: number
  quantity: number
  unitCost: number
  taxCategoryId: number
}

interface ImportProductRequest {
  warehouseId?: number
  supplierId: number
  date?: string
  supplierInvoiceNo?: string
  note?: string
  draft?: boolean
  items: ImportProductItemRequest[]
}

// PUT /purchase-orders/{id} – chỉ áp dụng cho phiếu DRAFT, bỏ trống = giữ nguyên
interface UpdatePurchaseOrderRequest {
  warehouseId?: number
  supplierId?: number
  date?: string
  supplierInvoiceNo?: string
  note?: string
  items?: ImportProductItemRequest[]
}

export type {
  PurchaseOrderStatus,
  PurchaseOrderPaymentStatus,
  PurchaseOrderListItem,
  PurchaseOrderItem,
  PurchaseOrderDetail,
  ImportProductItemRequest,
  ImportProductRequest,
  UpdatePurchaseOrderRequest
}
