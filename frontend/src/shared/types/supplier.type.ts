// Khớp với enums/DTO của backend cho module 05-suppliers
type PaymentTerm = 'COD' | 'NET_30' | 'NET_60'
type SupplierStatus = 'ACTIVE' | 'INACTIVE'
type SupplierPaymentMethod = 'CASH' | 'TRANSFER'
type AllocationMode = 'FIFO' | 'MANUAL'
type SupplierPaymentKind = 'ORDER' | 'OPENING'
type SupplierPurchaseOrderStatus = 'DRAFT' | 'COMPLETED' | 'CANCELLED'
type SupplierPaymentStatus = 'UNPAID' | 'PARTIAL' | 'PAID'

interface Supplier {
  id: number
  code: string
  name: string
  taxCode: string
  phone: string
  email: string
  address: string
  contactPerson: string
  paymentTerm: PaymentTerm
  openingBalance: number
  status: SupplierStatus
  debt: number
}

interface CreateSupplierRequest {
  name: string
  taxCode: string
  address: string
  phone: string
  email: string
  contactPerson: string
  paymentTerm: PaymentTerm
  openingBalance: number
}

interface UpdateSupplierRequest {
  name?: string
  taxCode?: string
  address?: string
  phone?: string
  email?: string
  contactPerson?: string
  paymentTerm?: PaymentTerm
}

// Một mục tối thiểu để mở modal lịch sử/công nợ từ cả bảng NCC và bảng công nợ
interface SupplierRef {
  id: number
  code: string
  name: string
}

interface SupplierDebtSummary {
  id: number
  code: string
  name: string
  totalDebt: number
  overdueDebt: number
  openingBalance: number
  orderDebt: number
}

interface SupplierDebtItem {
  id: number
  code: string
  date: string
  dueDate: string | null
  totalAmount: number
  paidAmount: number
  remainingAmount: number
}

interface SupplierDebtDetail {
  openingBalance: number
  items: SupplierDebtItem[]
  totalDebt: number
}

interface SupplierPayment {
  id: number
  code: string
  amount: number
  paymentMethod: SupplierPaymentMethod
  paymentDate: string
  note: string | null
  kind: SupplierPaymentKind
}

interface SupplierPaymentAllocation {
  purchaseOrderId: number
  purchaseOrderCode: string
  purchaseOrderDate: string
  purchaseOrderTotalAmount: number
  amount: number
}

// Khớp với SupplierPaymentDetailResponse; dùng cho cả POST /suppliers/payments và GET /suppliers/payments/{id}
interface SupplierPaymentDetail {
  id: number
  code: string
  supplierId: number
  supplierCode: string
  supplierName: string
  amount: number
  paymentMethod: SupplierPaymentMethod
  paymentDate: string
  kind: SupplierPaymentKind
  note: string | null
  createdBy: string
  createdAt: string
  allocations: SupplierPaymentAllocation[]
}

interface SupplierPaymentAllocationRequest {
  purchaseOrderId: number
  amount: number
}

interface CreateSupplierPaymentRequest {
  supplierId: number
  amount: number
  paymentMethod: SupplierPaymentMethod
  paymentDate?: string
  note?: string
  mode: AllocationMode
  allocations?: SupplierPaymentAllocationRequest[]
}

interface PayOpeningBalanceRequest {
  amount: number
  paymentMethod: SupplierPaymentMethod
  paymentDate?: string
  note?: string
}

interface OpeningPaymentResult {
  paymentId: number
  paymentCode: string
  amount: number
  paymentMethod: SupplierPaymentMethod
  paymentDate: string
  remainingOpeningBalance: number
  orderDebt: number
  totalDebt: number
}

// Dùng cho tab lịch sử phiếu nhập của NCC
interface SupplierPurchaseOrderSummary {
  id: number
  code: string
  date: string
  status: SupplierPurchaseOrderStatus
  subtotal: number
  taxAmount: number
  totalAmount: number
  paidAmount: number
  paymentStatus: SupplierPaymentStatus
}

export type {
  PaymentTerm,
  SupplierStatus,
  SupplierPaymentMethod,
  AllocationMode,
  SupplierPaymentKind,
  SupplierPurchaseOrderStatus,
  SupplierPaymentStatus,
  Supplier,
  CreateSupplierRequest,
  UpdateSupplierRequest,
  SupplierRef,
  SupplierDebtSummary,
  SupplierDebtItem,
  SupplierDebtDetail,
  SupplierPayment,
  SupplierPaymentAllocation,
  SupplierPaymentDetail,
  SupplierPaymentAllocationRequest,
  CreateSupplierPaymentRequest,
  PayOpeningBalanceRequest,
  OpeningPaymentResult,
  SupplierPurchaseOrderSummary
}
