import { Alert, Button } from 'antd'
import useWarehouseOptions from '@/shared/hook/useWarehouseOptions'
import StocktakeHeader from './components/stocktake-header'
import StocktakeToolbar from './components/stocktake-toolbar'
import StocktakeTable from './components/stocktake-table'
import StocktakeCreateModal from './components/stocktake-create-modal'
import StocktakeDetailModal from './components/stocktake-detail-modal'
import StocktakeRejectModal from './components/stocktake-reject-modal'
import useStocktakeActions from './hooks/use-stocktake-actions'
import useStocktakeList from './hooks/use-stocktake-list'

const StocktakesPage = () => {
  const stocktakeList = useStocktakeList()
  const {
    warehouses,
    defaultWarehouse,
    isLoading: isWarehouseLoading,
    loadError: warehouseError
  } = useWarehouseOptions()

  const {
    isCreateOpen,
    detailId,
    detailVersion,
    rejectTarget,
    rejectTitle,
    openCreate,
    closeCreate,
    handleCreate,
    openDetail,
    closeDetail,
    handleSubmit,
    handleApprove,
    handleDelete,
    openReject,
    closeReject,
    handleReject
  } = useStocktakeActions({
    onReload: stocktakeList.reload,
    onGoToFirstPage: stocktakeList.goToFirstPage
  })

  return (
    <div className='mx-auto flex max-w-6xl flex-col gap-5'>
      <StocktakeHeader isLoading={stocktakeList.isLoading} onReload={stocktakeList.reload} onCreate={openCreate} />

      {warehouseError && (
        <Alert type='warning' showIcon message='Không tải được danh sách kho' description={warehouseError} />
      )}

      <StocktakeToolbar
        filters={stocktakeList.filters}
        warehouses={warehouses}
        isWarehouseLoading={isWarehouseLoading}
        total={stocktakeList.total}
        onChange={stocktakeList.updateFilters}
        onReset={stocktakeList.resetFilters}
      />

      {stocktakeList.loadError ? (
        <Alert
          type='error'
          showIcon
          message='Không tải được danh sách phiếu kiểm kê'
          description={stocktakeList.loadError}
          action={
            <Button size='small' onClick={stocktakeList.reload}>
              Thử lại
            </Button>
          }
        />
      ) : (
        <StocktakeTable
          data={stocktakeList.stocktakes}
          isLoading={stocktakeList.isLoading}
          page={stocktakeList.page}
          pageSize={stocktakeList.pageSize}
          total={stocktakeList.total}
          onPageChange={stocktakeList.handlePageChange}
          onCreate={openCreate}
          onDetail={openDetail}
          onSubmit={handleSubmit}
          onApprove={handleApprove}
          onReject={openReject}
          onDelete={handleDelete}
        />
      )}

      <StocktakeCreateModal
        open={isCreateOpen}
        warehouses={warehouses}
        defaultWarehouse={defaultWarehouse}
        isWarehouseLoading={isWarehouseLoading}
        onCancel={closeCreate}
        onSubmit={handleCreate}
      />

      <StocktakeDetailModal
        stocktakeId={detailId}
        version={detailVersion}
        onClose={closeDetail}
        onSubmit={handleSubmit}
        onApprove={handleApprove}
        onReject={openReject}
        onDelete={handleDelete}
        onSaved={stocktakeList.reload}
      />

      <StocktakeRejectModal
        open={Boolean(rejectTarget)}
        title={rejectTitle}
        onCancel={closeReject}
        onSubmit={handleReject}
      />
    </div>
  )
}

export default StocktakesPage
