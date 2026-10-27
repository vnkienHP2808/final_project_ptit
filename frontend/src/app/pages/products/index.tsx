import { Alert, Button, Tabs } from 'antd'
import { useSearchParams } from 'react-router-dom'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import { PRODUCT_POS_ROLES, PRODUCT_WRITE_ROLES } from '@/shared/constants/menu.constant'
import ProductHeader, { type ProductTabKey } from './components/product-header'
import ProductToolbar from './components/product-toolbar'
import ProductTable from './components/product-table'
import ProductDetailModal from './components/product-detail-modal'
import ProductFormModal from './components/product-form-modal'
import ProductPosLookupModal from './components/product-pos-lookup-modal'
import CategoryTab from './components/category-tab'
import CategoryFormModal from './components/category-form-modal'
import useProductCategories from './hooks/use-product-categories'
import useProductList from './hooks/use-product-list'
import useProductActions from './hooks/use-product-actions'
import useCategoryList from './hooks/use-category-list'
import useCategoryActions from './hooks/use-category-actions'

// Tab được giữ trên URL để F5 hoặc mở link chia sẻ vẫn vào đúng màn hình
const PRODUCTS_TAB: ProductTabKey = 'products'
const CATEGORIES_TAB: ProductTabKey = 'categories'

const ProductsPage = () => {
  const { user } = useAuthenHook()
  const [searchParams, setSearchParams] = useSearchParams()
  const productList = useProductList()
  const categoryState = useProductCategories()
  const categoryList = useCategoryList()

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

  const {
    isFormOpen: isCategoryFormOpen,
    editingCategory,
    openCreateModal: openCreateCategoryModal,
    openEditModal: openEditCategoryModal,
    closeFormModal: closeCategoryFormModal,
    handleSave: handleCategorySave,
    handleDelete: handleCategoryDelete
  } = useCategoryActions({
    onReload: categoryList.reload,
    onGoToFirstPage: categoryList.goToFirstPage,
    onChanged: categoryState.reload
  })

  const canWrite = user?.roles.some((role) => PRODUCT_WRITE_ROLES.includes(role)) ?? false
  const canPosLookup = user?.roles.some((role) => PRODUCT_POS_ROLES.includes(role)) ?? false

  const activeTab: ProductTabKey = searchParams.get('tab') === CATEGORIES_TAB ? CATEGORIES_TAB : PRODUCTS_TAB

  const handleTabChange = (key: string) => {
    const nextParams = new URLSearchParams(searchParams)
    if (key === CATEGORIES_TAB) nextParams.set('tab', CATEGORIES_TAB)
    else nextParams.delete('tab')
    setSearchParams(nextParams, { replace: true })
  }

  const isProductsTab = activeTab === PRODUCTS_TAB

  return (
    <div className='mx-auto flex max-w-6xl flex-col gap-5'>
      <ProductHeader
        activeTab={activeTab}
        isLoading={isProductsTab ? productList.isLoading : categoryList.isLoading}
        canWrite={canWrite}
        canPosLookup={canPosLookup}
        onReload={isProductsTab ? productList.reload : categoryList.reload}
        onCreateProduct={openCreateModal}
        onCreateCategory={openCreateCategoryModal}
        onPosLookup={openPosLookup}
      />

      <Tabs
        activeKey={activeTab}
        onChange={handleTabChange}
        items={[
          {
            key: PRODUCTS_TAB,
            label: 'Sản phẩm',
            children: (
              <div className='flex flex-col gap-5'>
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
              </div>
            )
          },
          {
            key: CATEGORIES_TAB,
            label: 'Nhóm hàng',
            children: (
              <div className='flex flex-col gap-4'>
                {!canWrite && (
                  <Alert
                    type='warning'
                    showIcon
                    message='Bạn đang xem ở chế độ chỉ đọc'
                    description='Chỉ Nhân viên kho hoặc Chủ doanh nghiệp được thêm, sửa, xóa nhóm hàng.'
                  />
                )}

                <CategoryTab
                  data={categoryList.categories}
                  isLoading={categoryList.isLoading}
                  loadError={categoryList.loadError}
                  canWrite={canWrite}
                  search={categoryList.search}
                  page={categoryList.page}
                  pageSize={categoryList.pageSize}
                  total={categoryList.total}
                  onSearchChange={categoryList.handleSearchChange}
                  onPageChange={categoryList.handlePageChange}
                  onReload={categoryList.reload}
                  onCreate={openCreateCategoryModal}
                  onEdit={openEditCategoryModal}
                  onDelete={handleCategoryDelete}
                />
              </div>
            )
          }
        ]}
      />

      <ProductDetailModal product={detailProduct} onCancel={closeDetailModal} />

      <ProductFormModal
        open={isFormOpen}
        product={editingProduct}
        categories={categoryState.categories}
        isCategoryLoading={categoryState.isLoading}
        onCancel={closeFormModal}
        onSubmit={handleFormSubmit}
        onCategoryCreated={categoryState.reload}
      />

      <CategoryFormModal
        open={isCategoryFormOpen}
        category={editingCategory}
        onCancel={closeCategoryFormModal}
        onSubmit={handleCategorySave}
      />

      <ProductPosLookupModal open={isPosLookupOpen} onCancel={closePosLookup} />
    </div>
  )
}

export default ProductsPage
