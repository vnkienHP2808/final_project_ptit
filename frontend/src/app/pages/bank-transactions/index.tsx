import { Alert, Button } from 'antd'
import AssignInvoiceModal from './components/assign-invoice-modal'
import BankTransactionDetailModal from './components/bank-transaction-detail-modal'
import BankTransactionHeader from './components/bank-transaction-header'
import BankTransactionTable from './components/bank-transaction-table'
import BankTransactionToolbar from './components/bank-transaction-toolbar'
import useBankTransactionActions from './hooks/use-bank-transaction-actions'
import useBankTransactionList from './hooks/use-bank-transaction-list'

const BankTransactionsPage = () => {
  const bankTransactionList = useBankTransactionList()
  const {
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
  } = useBankTransactionActions({ onReload: bankTransactionList.reload })

  return (
    <div className='mx-auto flex max-w-7xl flex-col gap-5'>
      <BankTransactionHeader isLoading={bankTransactionList.isLoading} onReload={bankTransactionList.reload} />

      <BankTransactionToolbar
        filters={bankTransactionList.filters}
        total={bankTransactionList.total}
        onChange={bankTransactionList.updateFilters}
        onReset={bankTransactionList.resetFilters}
      />

      {bankTransactionList.loadError ? (
        <Alert
          type='error'
          showIcon
          message='Không tải được danh sách giao dịch ngân hàng'
          description={bankTransactionList.loadError}
          action={
            <Button size='small' onClick={bankTransactionList.reload}>
              Thử lại
            </Button>
          }
        />
      ) : (
        <BankTransactionTable
          data={bankTransactionList.transactions}
          isLoading={bankTransactionList.isLoading}
          loadingTransactionId={loadingTransactionId}
          page={bankTransactionList.page}
          pageSize={bankTransactionList.pageSize}
          total={bankTransactionList.total}
          onPageChange={bankTransactionList.handlePageChange}
          onDetail={openDetail}
        />
      )}

      <BankTransactionDetailModal detail={detail} onClose={closeDetail} onAssign={openAssign} onRefund={markRefunded} />

      <AssignInvoiceModal
        transaction={assignTransaction}
        isSubmitting={isSubmitting}
        onCancel={closeAssign}
        onSubmit={assignInvoice}
      />
    </div>
  )
}

export default BankTransactionsPage
