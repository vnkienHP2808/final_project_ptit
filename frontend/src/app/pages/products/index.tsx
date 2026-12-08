import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ERP_ACTION_EVENT, type ErpActionDetail } from '@/app/pages/assistant/components/action-cards/erp-action-event'
import { Alert, Button, Card, Tabs } from '@/shared/design-system'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import { PRODUCT_WRITE_ROLES, TAX_ALERT_ROLES } from '@/shared/constants/menu.constant'
import ProductHeader, { type ProductTabKey } from './components/product-header'
import ProductToolbar from './components/product-toolbar'
import ProductTable from './components/product-table'
import ProductFormModal from './components/product-form-modal'
import CategoryTab from './components/category-tab'
import CategoryFormModal from './components/category-form-modal'
import ProductImportModal from './components/product-import-modal'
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
  const navigate = useNavigate()
  const productList = useProductList()
  // Trợ lý nhập sản phẩm từ file đính kèm (Đợt 5) khi trang này đang mở phía sau panel: tải lại danh sách
  const { reload: reloadProducts } = productList
  useEffect(() => {
    const onApplied = (event: Event) => {
      if ((event as CustomEvent<ErpActionDetail>).detail?.kind === 'import_products') reloadProducts()
    }
    window.addEventListener(ERP_ACTION_EVENT, onApplied)
    return () => window.removeEventListener(ERP_ACTION_EVENT, onApplied)
  }, [reloadProducts])
  const categoryState = useProductCategories()
  const categoryList = useCategoryList()
  const [isImportOpen, setImportOpen] = useState(false)

  const { isFormOpen, editingProduct, openCreateModal, closeFormModal, handleFormSubmit } = useProductActions({
    onReload: productList.reload,
    onGoToFirstPage: productList.goToFirstPage
  })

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
  // Kế toán/chủ doanh nghiệp thấy gợi ý mức VAT của AI trong form (nhóm quyền "tax" của AI)
  const canCheckTax = user?.roles.some((role) => TAX_ALERT_ROLES.includes(role)) ?? false

  const activeTab: ProductTabKey = searchParams.get('tab') === CATEGORIES_TAB ? CATEGORIES_TAB : PRODUCTS_TAB

  const handleTabChange = (key: string) => {
    const nextParams = new URLSearchParams(searchParams)
    if (key === CATEGORIES_TAB) nextParams.set('tab', CATEGORIES_TAB)
    else nextParams.delete('tab')
    setSearchParams(nextParams, { replace: true })
  }

  const isProductsTab = activeTab === PRODUCTS_TAB

  return (
    <div className='app-products-page flex w-full min-w-0 flex-col gap-[18px]'>
      <ProductHeader
        activeTab={activeTab}
        isLoading={isProductsTab ? productList.isLoading : categoryList.isLoading}
        canWrite={canWrite}
        onReload={isProductsTab ? productList.reload : categoryList.reload}
        onCreateProduct={openCreateModal}
        onCreateCategory={openCreateCategoryModal}
        onImport={() => setImportOpen(true)}
      />

      <Tabs
        value={activeTab}
        onChange={handleTabChange}
        tabs={[
          { value: PRODUCTS_TAB, label: 'Sản phẩm' },
          { value: CATEGORIES_TAB, label: 'Nhóm hàng' }
        ]}
      />

      {isProductsTab ? (
        <div className='flex flex-col gap-4'>
          {!canWrite && (
            <Alert tone='warning' title='Bạn đang xem ở chế độ chỉ đọc'>
              Chỉ Nhân viên kho hoặc Chủ doanh nghiệp được thêm, sửa, xóa sản phẩm và biến thể.
            </Alert>
          )}

          {categoryState.loadError && (
            <Alert
              tone='warning'
              title='Không tải được nhóm sản phẩm'
              actions={
                <Button size='sm' onClick={categoryState.reload}>
                  Thử lại
                </Button>
              }
            >
              {categoryState.loadError}
            </Alert>
          )}

          <Card flush>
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
              <div className='p-4'>
                <Alert
                  tone='danger'
                  title='Không tải được danh sách sản phẩm'
                  actions={
                    <Button size='sm' onClick={productList.reload}>
                      Thử lại
                    </Button>
                  }
                >
                  {productList.loadError}
                </Alert>
              </div>
            ) : (
              <ProductTable
                data={productList.products}
                isLoading={productList.isLoading}
                canWrite={canWrite}
                page={productList.page}
                pageSize={productList.pageSize}
                total={productList.total}
                onPageChange={productList.handlePageChange}
                onCreate={openCreateModal}
                onOpen={(product) => navigate(`/products/${product.productId}`)}
              />
            )}
          </Card>
        </div>
      ) : (
        <div className='flex flex-col gap-4'>
          {!canWrite && (
            <Alert tone='warning' title='Bạn đang xem ở chế độ chỉ đọc'>
              Chỉ Nhân viên kho hoặc Chủ doanh nghiệp được thêm, sửa, xóa nhóm hàng.
            </Alert>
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
      )}

      <ProductFormModal
        open={isFormOpen}
        product={editingProduct}
        categories={categoryState.categories}
        isCategoryLoading={categoryState.isLoading}
        onCancel={closeFormModal}
        onSubmit={handleFormSubmit}
        onCategoryCreated={categoryState.reload}
        canCheckTax={canCheckTax}
      />

      <ProductImportModal open={isImportOpen} onClose={() => setImportOpen(false)} onImported={productList.reload} />

      <CategoryFormModal
        open={isCategoryFormOpen}
        category={editingCategory}
        onCancel={closeCategoryFormModal}
        onSubmit={handleCategorySave}
      />
    </div>
  )
}

export default ProductsPage
