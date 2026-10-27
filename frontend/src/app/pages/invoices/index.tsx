import { Alert, Button } from 'antd'
import InvoiceHeader from './components/invoice-header'
import InvoiceToolbar from './components/invoice-toolbar'
import InvoiceTable from './components/invoice-table'
import InvoiceDetailModal from './components/invoice-detail-modal'
import InvoicePosModal from './components/invoice-pos-modal'
import InvoiceTransferModal from './components/invoice-transfer-modal'
import useCustomerOptions from './hooks/use-customer-options'
import useInvoiceActions from './hooks/use-invoice-actions'
import useInvoiceList from './hooks/use-invoice-list'

const InvoicesPage = () => {
  const invoiceList = useInvoiceList()
  const customerOptions = useCustomerOptions()

  const {
    isPosOpen,
    detailInvoice,
    transferInfo,
    loadingInvoiceId,
    openPos,
    closePos,
    openDetail,
    closeDetail,
    handleCashCreated,
    handleTransferCreated,
    closeTransfer,
    handleConfirmTransfer,
    handleCancelTransfer
  } = useInvoiceActions({ onReload: invoiceList.reload })

  return (
    <div className='mx-auto flex max-w-6xl flex-col gap-5'>
      <InvoiceHeader isLoading={invoiceList.isLoading} onReload={invoiceList.reload} onOpenPos={openPos} />

      <InvoiceToolbar
        filters={invoiceList.filters}
        customers={customerOptions.customers}
        isCustomerLoading={customerOptions.isLoading}
        total={invoiceList.total}
        onCustomerSearch={customerOptions.searchCustomers}
        onChange={invoiceList.updateFilters}
        onReset={invoiceList.resetFilters}
      />

      {invoiceList.loadError ? (
        <Alert
          type='error'
          showIcon
          message='Không tải được danh sách hóa đơn'
          description={invoiceList.loadError}
          action={
            <Button size='small' onClick={invoiceList.reload}>
              Thử lại
            </Button>
          }
        />
      ) : (
        <InvoiceTable
          data={invoiceList.invoices}
          isLoading={invoiceList.isLoading}
          loadingInvoiceId={loadingInvoiceId}
          page={invoiceList.page}
          pageSize={invoiceList.pageSize}
          total={invoiceList.total}
          onPageChange={invoiceList.handlePageChange}
          onOpenPos={openPos}
          onDetail={openDetail}
          onConfirm={handleConfirmTransfer}
          onCancel={handleCancelTransfer}
        />
      )}

      <InvoicePosModal
        open={isPosOpen}
        onCancel={closePos}
        onCashCreated={handleCashCreated}
        onTransferCreated={handleTransferCreated}
      />

      <InvoiceDetailModal
        invoice={detailInvoice}
        loadingInvoiceId={loadingInvoiceId}
        onClose={closeDetail}
        onConfirm={handleConfirmTransfer}
        onCancel={handleCancelTransfer}
      />

      <InvoiceTransferModal
        info={transferInfo}
        loadingInvoiceId={loadingInvoiceId}
        onClose={closeTransfer}
        onConfirm={handleConfirmTransfer}
        onCancel={handleCancelTransfer}
      />
    </div>
  )
}

export default InvoicesPage
