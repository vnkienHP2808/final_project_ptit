import { Alert, Button, Card } from '@/shared/design-system'
import { INVOICE_ROLES } from '@/shared/constants/menu.constant'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import InvoiceHeader from './components/invoice-header'
import InvoiceToolbar from './components/invoice-toolbar'
import InvoiceTable from './components/invoice-table'
import InvoiceDetailModal from './components/invoice-detail-modal'
import InvoicePosModal from './components/invoice-pos-modal'
import InvoiceReturnModal from './components/invoice-return-modal'
import InvoiceTransferModal from './components/invoice-transfer-modal'
import useCustomerOptions from './hooks/use-customer-options'
import useInvoiceActions from './hooks/use-invoice-actions'
import useInvoiceList from './hooks/use-invoice-list'

const InvoicesPage = () => {
  const { user } = useAuthenHook()
  const invoiceList = useInvoiceList()
  const customerOptions = useCustomerOptions()

  const {
    isPosOpen,
    detailInvoice,
    transferInfo,
    loadingInvoiceId,
    returnSource,
    openPos,
    closePos,
    openDetail,
    closeDetail,
    openReturn,
    closeReturn,
    handleReturnCreated,
    handleCashCreated,
    handleTransferCreated,
    closeTransfer,
    handleConfirmTransfer,
    handleCancelTransfer
  } = useInvoiceActions({ onReload: invoiceList.reload })

  // Route đã chặn theo INVOICE_ROLES; kiểm thêm ở đây để nút bán hàng không lộ ra nếu route đổi quyền
  const canSell = user?.roles.some((role) => INVOICE_ROLES.includes(role)) ?? false

  return (
    <div className='flex w-full min-w-0 flex-col gap-5'>
      <InvoiceHeader
        isLoading={invoiceList.isLoading}
        onReload={invoiceList.reload}
        onOpenPos={canSell ? openPos : undefined}
      />

      <Card flush title='Lịch sử hóa đơn' icon='file-text'>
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
          <div className='p-4'>
            <Alert
              tone='danger'
              title='Không tải được danh sách hóa đơn'
              actions={
                <Button size='sm' onClick={invoiceList.reload}>
                  Thử lại
                </Button>
              }
            >
              {invoiceList.loadError}
            </Alert>
          </div>
        ) : (
          <InvoiceTable
            data={invoiceList.invoices}
            isLoading={invoiceList.isLoading}
            loadingInvoiceId={loadingInvoiceId}
            page={invoiceList.page}
            pageSize={invoiceList.pageSize}
            total={invoiceList.total}
            onPageChange={invoiceList.handlePageChange}
            onOpenPos={canSell ? openPos : undefined}
            onDetail={openDetail}
            onReturn={canSell ? openReturn : undefined}
            onConfirm={handleConfirmTransfer}
            onCancel={handleCancelTransfer}
          />
        )}
      </Card>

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
        onReturn={canSell ? openReturn : undefined}
        onOpenInvoice={openDetail}
      />

      <InvoiceReturnModal source={returnSource} onCancel={closeReturn} onCreated={handleReturnCreated} />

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
