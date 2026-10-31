import { Alert, Button, Card } from '@/shared/design-system'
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
        <Alert tone='warning' title='Không tải được danh sách kho'>
          {warehouseError}
        </Alert>
      )}

      {/* Thanh lọc, bảng và phân trang chung một thẻ flush theo quy ước của design system */}
      <Card flush title='Danh sách phiếu kiểm kê' icon='audit'>
        <StocktakeToolbar
          filters={stocktakeList.filters}
          warehouses={warehouses}
          isWarehouseLoading={isWarehouseLoading}
          total={stocktakeList.total}
          onChange={stocktakeList.updateFilters}
          onReset={stocktakeList.resetFilters}
        />

        {stocktakeList.loadError ? (
          <div className='p-[18px]'>
            <Alert
              tone='danger'
              title='Không tải được danh sách phiếu kiểm kê'
              actions={
                <Button size='sm' icon='reload' onClick={stocktakeList.reload}>
                  Thử lại
                </Button>
              }
            >
              {stocktakeList.loadError}
            </Alert>
          </div>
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
      </Card>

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
