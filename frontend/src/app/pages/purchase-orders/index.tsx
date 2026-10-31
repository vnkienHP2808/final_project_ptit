import { Alert, Button, Card } from '@/shared/design-system'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import { PURCHASE_ORDER_READ_ROLES, PURCHASE_ORDER_WRITE_ROLES } from '@/shared/constants/menu.constant'
import PurchaseOrderHeader from './components/purchase-order-header'
import PurchaseOrderToolbar from './components/purchase-order-toolbar'
import PurchaseOrderTable from './components/purchase-order-table'
import PurchaseOrderCreateModal from './components/purchase-order-create-modal'
import PurchaseOrderDetailModal from './components/purchase-order-detail-modal'
import usePurchaseOrderList from './hooks/use-purchase-order-list'
import usePurchaseOrderActions from './hooks/use-purchase-order-actions'

const PurchaseOrdersPage = () => {
  const { user } = useAuthenHook()
  const {
    orders,
    total,
    page,
    pageSize,
    supplierId,
    date,
    isLoading,
    loadError,
    reload,
    handleSupplierChange,
    handleDateChange,
    handleResetFilters,
    handlePageChange,
    goToFirstPage
  } = usePurchaseOrderList()

  const {
    isCreateOpen,
    editingOrder,
    detailOrder,
    loadingActionId,
    openCreateModal,
    closeFormModal,
    openDetailModal,
    closeDetailModal,
    openEditModal,
    handleFormSubmit,
    handleComplete,
    handleCancel
  } = usePurchaseOrderActions({ onReload: reload, onGoToFirstPage: goToFirstPage })

  const canRead = user?.roles.some((role) => PURCHASE_ORDER_READ_ROLES.includes(role)) ?? false
  const canWrite = user?.roles.some((role) => PURCHASE_ORDER_WRITE_ROLES.includes(role)) ?? false

  return (
    <div className='mx-auto flex max-w-6xl flex-col gap-5'>
      <PurchaseOrderHeader
        isLoading={isLoading}
        canWrite={canWrite && canRead}
        onReload={reload}
        onCreate={openCreateModal}
      />

      <Card flush title='Danh sách phiếu nhập' icon='inbox'>
        <PurchaseOrderToolbar
          supplierId={supplierId}
          date={date}
          total={total}
          onSupplierChange={handleSupplierChange}
          onDateChange={handleDateChange}
          onReset={handleResetFilters}
        />

        {loadError ? (
          <div className='p-4'>
            <Alert
              tone='danger'
              title='Không tải được danh sách phiếu nhập'
              actions={
                <Button size='sm' onClick={reload}>
                  Thử lại
                </Button>
              }
            >
              {loadError}
            </Alert>
          </div>
        ) : (
          <PurchaseOrderTable
            data={orders}
            isLoading={isLoading}
            canWrite={canWrite}
            loadingActionId={loadingActionId}
            page={page}
            pageSize={pageSize}
            total={total}
            onPageChange={handlePageChange}
            onCreate={openCreateModal}
            onDetail={openDetailModal}
            onEdit={openEditModal}
            onComplete={handleComplete}
            onCancelOrder={handleCancel}
          />
        )}
      </Card>

      <PurchaseOrderCreateModal
        open={isCreateOpen || Boolean(editingOrder)}
        editOrder={editingOrder}
        onCancel={closeFormModal}
        onSubmit={handleFormSubmit}
      />

      <PurchaseOrderDetailModal
        open={Boolean(detailOrder)}
        orderId={detailOrder?.id ?? null}
        orderCode={detailOrder?.code}
        onCancel={closeDetailModal}
      />
    </div>
  )
}

export default PurchaseOrdersPage
