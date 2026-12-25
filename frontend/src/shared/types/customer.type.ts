// Khớp với enums/DTO của backend cho module 04-customers
type CustomerGroup = 'RETAIL' | 'WHOLESALE' | 'VIP'

interface Customer {
  id: number
  code: string
  name: string
  phone: string | null
  email: string | null
  address: string | null
  customerGroup: CustomerGroup
  customerGroupPolicyId: number
  point: number
  note: string
}

interface CustomerGroupPolicy {
  id: number
  customerGroup: CustomerGroup
  defaultDiscountRate: number
  maxDiscountRate: number | null
}

interface CreateCustomerRequest {
  name: string
  phone?: string
  email?: string
  address?: string
  customerGroup?: CustomerGroup
  note?: string
}

interface UpdateCustomerRequest {
  name?: string
  phone?: string
  email?: string
  address?: string
  customerGroup?: CustomerGroup
  note?: string
}

// GET /customers/pos – thông tin khách và hạn mức chiết khấu theo nhóm
interface CustomerPos {
  id: number
  code: string
  name: string
  phone: string | null
  customerGroup: CustomerGroup
  point: number
  defaultDiscountRate: number | null
  maxDiscountRate: number | null
}

type InvoiceType = 'SALE' | 'RETURN'
type InvoiceStatus = 'DRAFT' | 'COMPLETED' | 'CANCELLED'
type InvoicePaymentMethod = 'CASH' | 'TRANSFER'

interface CustomerInvoiceSummary {
  invoiceId: number
  code: string
  createdAt: string
  type: InvoiceType
  paymentMethod: InvoicePaymentMethod | null
  subtotal: number
  discountAmount: number
  taxAmount: number
  totalAmount: number
  status: InvoiceStatus
  itemCount: number
}

// GET /customers/{id}/invoices – backend trả kèm thông tin khách và tổng số hóa đơn
interface CustomerInvoiceHistory {
  customerId: number
  customerName: string
  phone: string | null
  email: string | null
  totalElements: number
  totalPages: number
  invoices: CustomerInvoiceSummary[]
}

export type {
  CustomerGroup,
  Customer,
  CustomerGroupPolicy,
  CreateCustomerRequest,
  UpdateCustomerRequest,
  CustomerPos,
  InvoiceType,
  InvoiceStatus,
  InvoicePaymentMethod,
  CustomerInvoiceSummary,
  CustomerInvoiceHistory
}
