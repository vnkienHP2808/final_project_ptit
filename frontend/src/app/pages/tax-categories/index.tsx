import { Alert, Button, Card, Tag } from '@/shared/design-system'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import { TAX_CATEGORY_WRITE_ROLES } from '@/shared/constants/menu.constant'
import TaxCategoryHeader from './components/tax-category-header'
import TaxCategoryStats from './components/tax-category-stats'
import TaxCategoryTable from './components/tax-category-table'
import TaxCategoryFormModal from './components/tax-category-form-modal'
import AssignProductsModal from './components/assign-products-modal'
import useTaxCategoryList from './hooks/use-tax-category-list'
import useTaxCategoryActions from './hooks/use-tax-category-actions'

const TaxCategoriesPage = () => {
  const { user } = useAuthenHook()
  const {
    categories,
    total,
    page,
    pageSize,
    isLoading,
    loadError,
    summary,
    isSummaryLoading,
    reload,
    handlePageChange,
    goToFirstPage
  } = useTaxCategoryList()

  const {
    isFormOpen,
    editingCategory,
    assignCategory,
    openCreateModal,
    openEditModal,
    closeFormModal,
    closeAssignModal,
    setAssignCategory,
    handleSave,
    handleAssignProducts,
    handleDelete
  } = useTaxCategoryActions({ onReload: reload, onGoToFirstPage: goToFirstPage })

  const canWrite = user?.roles.some((role) => TAX_CATEGORY_WRITE_ROLES.includes(role)) ?? false

  return (
    <div className='mx-auto flex max-w-6xl flex-col gap-5'>
      <TaxCategoryHeader isLoading={isLoading} canWrite={canWrite} onReload={reload} onCreate={openCreateModal} />

      <TaxCategoryStats
        total={total}
        active={summary.active}
        upcoming={summary.upcoming}
        expired={summary.expired}
        isLoading={isSummaryLoading}
      />

      {!canWrite && (
        <Alert tone='warning' title='Bạn đang xem ở chế độ chỉ đọc'>
          Chỉ Kế toán hoặc Chủ doanh nghiệp được thêm, sửa, xóa và gán mức thuế cho sản phẩm.
        </Alert>
      )}

      {/* Bảng và phân trang chung một thẻ flush theo quy ước của design system */}
      <Card
        flush
        icon='unordered-list'
        title={
          <>
            Danh sách mức thuế
            <Tag tone='info'>{total}</Tag>
          </>
        }
      >
        {loadError ? (
          <div className='p-[18px]'>
            <Alert
              tone='danger'
              title='Không tải được danh sách mức thuế'
              actions={
                <Button size='sm' icon='reload' onClick={reload}>
                  Thử lại
                </Button>
              }
            >
              {loadError}
            </Alert>
          </div>
        ) : (
          <TaxCategoryTable
            data={categories}
            isLoading={isLoading}
            canWrite={canWrite}
            page={page}
            pageSize={pageSize}
            total={total}
            onPageChange={handlePageChange}
            onCreate={openCreateModal}
            onEdit={openEditModal}
            onAssign={setAssignCategory}
            onDelete={handleDelete}
          />
        )}
      </Card>

      <TaxCategoryFormModal
        open={isFormOpen}
        category={editingCategory}
        onCancel={closeFormModal}
        onSubmit={handleSave}
      />

      <AssignProductsModal
        open={Boolean(assignCategory)}
        category={assignCategory}
        onCancel={closeAssignModal}
        onSubmit={handleAssignProducts}
      />
    </div>
  )
}

export default TaxCategoriesPage
