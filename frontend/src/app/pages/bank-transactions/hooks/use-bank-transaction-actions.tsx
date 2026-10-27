import { useState } from 'react'
import { App } from 'antd'
import { RollbackOutlined } from '@ant-design/icons'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import bankTransactionService from '@/shared/services/bank-transaction.service'
import type {
  AssignInvoicePayload,
  BankTransactionDetail,
  BankTransactionSummary
} from '@/shared/types/bank-transaction.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatCurrency } from '@/shared/utils/number.util'

interface UseBankTransactionActionsOptions {
  onReload: () => void
}

const useBankTransactionActions = ({ onReload }: UseBankTransactionActionsOptions) => {
  const { showSuccess, showError } = useNotificationHook()
  const { modal } = App.useApp()

  const [detail, setDetail] = useState<BankTransactionDetail | null>(null)
  const [assignTransaction, setAssignTransaction] = useState<BankTransactionSummary | null>(null)
  const [loadingTransactionId, setLoadingTransactionId] = useState<number | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const openDetail = async (transaction: BankTransactionSummary) => {
    setLoadingTransactionId(transaction.id)
    try {
      const response = await bankTransactionService.getDetail(transaction.id)
      setDetail(response.data.data)
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setLoadingTransactionId(null)
    }
  }

  const closeDetail = () => {
    setDetail(null)
    setAssignTransaction(null)
  }

  const openAssign = (transaction: BankTransactionSummary) => setAssignTransaction(transaction)
  const closeAssign = () => setAssignTransaction(null)

  const assignInvoice = async (payload: AssignInvoicePayload) => {
    const transaction = assignTransaction
    if (!transaction) return false

    setIsSubmitting(true)
    try {
      const response = await bankTransactionService.resolve(transaction.id, {
        action: 'ASSIGN_INVOICE',
        invoiceId: payload.invoiceId,
        acceptAmountMismatch: payload.acceptAmountMismatch,
        note: payload.note
      })
      showSuccess(response.data.message)
      closeDetail()
      onReload()
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    } finally {
      setIsSubmitting(false)
    }
  }

  const markRefunded = (transaction: BankTransactionSummary) => {
    modal.confirm({
      title: 'Đánh dấu giao dịch đã hoàn tiền?',
      icon: <RollbackOutlined className='text-amber-500' />,
      content: (
        <div className='text-sm text-slate-600'>
          <p className='!mb-1'>
            Giao dịch <strong>{transaction.referenceCode || `#${transaction.id}`}</strong> với số tiền{' '}
            <strong>{formatCurrency(Number(transaction.amount))}</strong> sẽ được đánh dấu là đã hoàn tiền.
          </p>
          <p className='!mb-0 text-xs text-slate-500'>
            Chỉ xác nhận sau khi đã thực hiện chuyển khoản hoàn tiền cho khách.
          </p>
        </div>
      ),
      okText: 'Xác nhận đã hoàn tiền',
      cancelText: 'Để sau',
      onOk: async () => {
        setLoadingTransactionId(transaction.id)
        try {
          const response = await bankTransactionService.resolve(transaction.id, {
            action: 'MARK_REFUNDED'
          })
          showSuccess(response.data.message)
          closeDetail()
          onReload()
        } catch (error) {
          showError(getErrorMessage(error))
        } finally {
          setLoadingTransactionId(null)
        }
      }
    })
  }

  return {
    detail,
    assignTransaction,
    loadingTransactionId,
    isSubmitting,
    openDetail,
    closeDetail,
    openAssign,
    closeAssign,
    assignInvoice,
    markRefunded
  }
}

export default useBankTransactionActions
