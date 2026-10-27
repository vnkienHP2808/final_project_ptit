import dayjs from 'dayjs'
import type { BankTransactionStatus } from '@/shared/types/bank-transaction.type'
import type { InvoiceStatus } from '@/shared/types/invoice.type'

const BANK_TRANSACTION_STATUS_META: Record<BankTransactionStatus, { label: string; color: string }> = {
  UNMATCHED: { label: 'Chờ đối soát', color: 'gold' },
  MATCHED: { label: 'Đã khớp', color: 'green' },
  AMOUNT_MISMATCH: { label: 'Lệch số tiền', color: 'orange' },
  NEEDS_REFUND: { label: 'Cần hoàn tiền', color: 'red' },
  REFUNDED: { label: 'Đã hoàn tiền', color: 'blue' }
}

const INVOICE_STATUS_LABELS: Record<InvoiceStatus, { label: string; color: string }> = {
  DRAFT: { label: 'Chờ thanh toán', color: 'gold' },
  COMPLETED: { label: 'Hoàn tất', color: 'green' },
  CANCELLED: { label: 'Đã hủy', color: 'red' }
}

// Ba trạng thái backend cho phép xử lý tay
const RESOLVABLE_STATUSES: BankTransactionStatus[] = ['UNMATCHED', 'AMOUNT_MISMATCH', 'NEEDS_REFUND']

const isResolvableStatus = (status: BankTransactionStatus) => RESOLVABLE_STATUSES.includes(status)

const formatBankTransactionTime = (value: string | null) => (value ? dayjs(value).format('DD/MM/YYYY HH:mm') : '—')

export {
  BANK_TRANSACTION_STATUS_META,
  INVOICE_STATUS_LABELS,
  RESOLVABLE_STATUSES,
  isResolvableStatus,
  formatBankTransactionTime
}
