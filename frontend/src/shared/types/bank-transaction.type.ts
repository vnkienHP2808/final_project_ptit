import type { InvoiceStatus } from './invoice.type'

// Khớp enum BankTransactionStatus ở backend
type BankTransactionStatus = 'UNMATCHED' | 'MATCHED' | 'AMOUNT_MISMATCH' | 'NEEDS_REFUND' | 'REFUNDED'
type BankTransactionResolveAction = 'ASSIGN_INVOICE' | 'MARK_REFUNDED'

// GET /bank-transactions - một dòng lịch sử tiền vào từ webhook SePay
interface BankTransactionSummary {
  id: number
  referenceCode: string | null
  accountNumber: string | null
  amount: number
  content: string | null
  paymentCode: string | null
  bankTime: string | null
  status: BankTransactionStatus
  invoiceId: number | null
  note: string | null
}

// GET /bank-transactions/{id} - kèm thông tin hóa đơn đã gán (nếu có)
interface BankTransactionDetail {
  bankTransactionSummary: BankTransactionSummary
  invoiceCode: string | null
  invoiceStatus: InvoiceStatus | null
  invoiceTotalAmount: number | null
}

interface BankTransactionListFilters {
  /** Lọc đúng một ngày giao dịch, định dạng yyyy-MM-dd */
  date?: string
  status?: BankTransactionStatus
}

interface ResolveBankTransactionRequest {
  action: BankTransactionResolveAction
  invoiceId?: number
  acceptAmountMismatch?: boolean
  note?: string
}

// Dữ liệu form gán hóa đơn trên UI (action luôn là ASSIGN_INVOICE)
interface AssignInvoicePayload {
  invoiceId: number
  acceptAmountMismatch: boolean
  note?: string
}

export type {
  BankTransactionStatus,
  BankTransactionResolveAction,
  BankTransactionSummary,
  BankTransactionDetail,
  BankTransactionListFilters,
  ResolveBankTransactionRequest,
  AssignInvoicePayload
}
