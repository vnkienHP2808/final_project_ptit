import type { BankTransactionStatus, BankTransactionSummary } from '@/shared/types/bank-transaction.type'

// Nhãn cho ô lọc trạng thái; khi hiển thị dùng StatusBadge kind='bank' (cùng nhãn, có màu)
const BANK_TRANSACTION_STATUS_META: Record<BankTransactionStatus, { label: string }> = {
  UNMATCHED: { label: 'Chờ đối soát' },
  MATCHED: { label: 'Đã khớp' },
  AMOUNT_MISMATCH: { label: 'Lệch số tiền' },
  NEEDS_REFUND: { label: 'Cần hoàn tiền' },
  REFUNDED: { label: 'Đã hoàn tiền' }
}

// Ba trạng thái backend cho phép xử lý tay
const RESOLVABLE_STATUSES: BankTransactionStatus[] = ['UNMATCHED', 'AMOUNT_MISMATCH', 'NEEDS_REFUND']

const isResolvableStatus = (status: BankTransactionStatus) => RESOLVABLE_STATUSES.includes(status)

// Lệch dưới nửa xu coi như khớp (số tiền backend là BigDecimal)
const isAmountMismatch = (difference: number | null) => difference !== null && Math.abs(difference) > 0.005

// Giao dịch chưa có mã tham chiếu thì gọi bằng id
const transactionLabel = (transaction: Pick<BankTransactionSummary, 'id' | 'referenceCode'>) =>
  transaction.referenceCode || `#${transaction.id}`

export { BANK_TRANSACTION_STATUS_META, RESOLVABLE_STATUSES, isResolvableStatus, isAmountMismatch, transactionLabel }
