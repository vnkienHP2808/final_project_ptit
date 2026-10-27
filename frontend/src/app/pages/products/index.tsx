import { Alert, Button } from 'antd'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import { PRODUCT_POS_ROLES, PRODUCT_WRITE_ROLES } from '@/shared/constants/menu.constant'
import ProductHeader from './components/product-header'
import ProductToolbar from './components/product-toolbar'
import ProductTable from './components/product-table'
import ProductDetailModal from './components/product-detail-modal'
import ProductFormModal from './components/product-form-modal'
import ProductPosLookupModal from './components/product-pos-lookup-modal'
import useProductCategories from './hooks/use-product-categories'
import useProductList from './hooks/use-product-list'
import useProductActions from './hooks/use-product-actions'

const ProductsPage = () => {
  const { user } = useAuthenHook()
  const productList = useProductList()
  const categoryState = useProductCategories()

  const {
    isFormOpen,
    editingProduct,
    detailProduct,
    loadingProductId,
    isPosLookupOpen,
    openCreateModal,
    closeFormModal,
    openEditModal,
    openDetailModal,
    closeDetailModal,
    handleFormSubmit,
    handleDelete,
    openPosLookup,
    closePosLookup
  } = useProductActions({ onReload: productList.reload, onGoToFirstPage: productList.goToFirstPage })

  const canWrite = user?.roles.some((role) => PRODUCT_WRITE_ROLES.includes(role)) ?? false
  const canPosLookup = user?.roles.some((role) => PRODUCT_POS_ROLES.includes(role)) ?? false

  return (
    <div className='mx-auto flex max-w-6xl flex-col gap-5'>
      <ProductHeader
        isLoading={productList.isLoading}
        canWrite={canWrite}
        canPosLookup={canPosLookup}
        onReload={productList.reload}
        onCreate={openCreateModal}
        onPosLookup={openPosLookup}
      />

      {!canWrite && (
        <Alert
          type='warning'
          showIcon
          message='Bạn đang xem ở chế độ chỉ đọc'
          description='Chỉ Nhân viên kho hoặc Chủ doanh nghiệp được thêm, sửa, xóa sản phẩm và biến thể.'
        />
      )}

      {categoryState.loadError && (
        <Alert
          type='warning'
          showIcon
          message='Không tải được nhóm sản phẩm'
          description={categoryState.loadError}
          action={
            <Button size='small' onClick={categoryState.reload}>
              Thử lại
            </Button>
          }
        />
      )}

      <ProductToolbar
        search={productList.search}
        categoryId={productList.categoryId}
        categories={categoryState.categories}
        isCategoryLoading={categoryState.isLoading}
        total={productList.total}
        onSearchChange={productList.handleSearchChange}
        onCategoryChange={productList.handleCategoryChange}
        onReset={productList.handleResetFilters}
      />

      {productList.loadError ? (
        <Alert
          type='error'
          showIcon
          message='Không tải được danh sách sản phẩm'
          description={productList.loadError}
          action={
            <Button size='small' onClick={productList.reload}>
              Thử lại
            </Button>
          }
        />
      ) : (
        <ProductTable
          data={productList.products}
          isLoading={productList.isLoading}
          canWrite={canWrite}
          loadingProductId={loadingProductId}
          page={productList.page}
          pageSize={productList.pageSize}
          total={productList.total}
          onPageChange={productList.handlePageChange}
          onCreate={openCreateModal}
          onDetail={openDetailModal}
          onEdit={openEditModal}
          onDelete={handleDelete}
        />
      )}

      <ProductDetailModal product={detailProduct} onCancel={closeDetailModal} />

      <ProductFormModal
        open={isFormOpen}
        product={editingProduct}
        categories={categoryState.categories}
        isCategoryLoading={categoryState.isLoading}
        onCancel={closeFormModal}
        onSubmit={handleFormSubmit}
      />

      <ProductPosLookupModal open={isPosLookupOpen} onCancel={closePosLookup} />
    </div>
  )
}

export default ProductsPage
