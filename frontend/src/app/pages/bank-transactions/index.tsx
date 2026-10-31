import { Alert, Button, Card } from '@/shared/design-system'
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

      <Card flush title='Lịch sử giao dịch ngân hàng' icon='bank'>
        <BankTransactionToolbar
          filters={bankTransactionList.filters}
          total={bankTransactionList.total}
          onChange={bankTransactionList.updateFilters}
          onReset={bankTransactionList.resetFilters}
        />

        {bankTransactionList.loadError ? (
          <div className='p-4'>
            <Alert
              tone='danger'
              title='Không tải được danh sách giao dịch ngân hàng'
              actions={
                <Button size='sm' onClick={bankTransactionList.reload}>
                  Thử lại
                </Button>
              }
            >
              {bankTransactionList.loadError}
            </Alert>
          </div>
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
      </Card>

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
