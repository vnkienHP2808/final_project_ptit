import { Alert, Button, Card } from '@/shared/design-system'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import { CUSTOMER_ROLES } from '@/shared/constants/menu.constant'
import CustomerHeader from './components/customer-header'
import CustomerToolbar from './components/customer-toolbar'
import CustomerTable from './components/customer-table'
import CustomerFormModal from './components/customer-form-modal'
import CustomerHistoryModal from './components/customer-history-modal'
import CustomerPosLookupModal from './components/customer-pos-lookup-modal'
import useCustomerList from './hooks/use-customer-list'
import useCustomerActions from './hooks/use-customer-actions'

const CustomersPage = () => {
  const { user } = useAuthenHook()
  const {
    customers,
    total,
    page,
    pageSize,
    search,
    group,
    isLoading,
    loadError,
    reload,
    handleSearchChange,
    handleGroupChange,
    handleResetFilters,
    handlePageChange,
    goToFirstPage
  } = useCustomerList()

  const {
    isFormOpen,
    editingCustomer,
    historyCustomer,
    isPosLookupOpen,
    openCreateModal,
    openEditModal,
    closeFormModal,
    openHistoryModal,
    closeHistoryModal,
    openPosLookup,
    closePosLookup,
    handleSave,
    handleDelete
  } = useCustomerActions({ onReload: reload, onGoToFirstPage: goToFirstPage })

  const canWrite = user?.roles.some((role) => CUSTOMER_ROLES.includes(role)) ?? false

  return (
    <div className='mx-auto flex max-w-6xl flex-col gap-5'>
      <CustomerHeader
        isLoading={isLoading}
        canWrite={canWrite}
        onReload={reload}
        onCreate={openCreateModal}
        onPosLookup={openPosLookup}
      />

      {/* Thanh lọc, bảng và phân trang chung một thẻ flush theo quy ước của design system */}
      <Card flush title='Danh sách khách hàng' icon='team'>
        <CustomerToolbar
          search={search}
          group={group}
          total={total}
          onSearchChange={handleSearchChange}
          onGroupChange={handleGroupChange}
          onReset={handleResetFilters}
        />

        {loadError ? (
          <div className='p-[18px]'>
            <Alert
              tone='danger'
              title='Không tải được danh sách khách hàng'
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
          <CustomerTable
            data={customers}
            isLoading={isLoading}
            canWrite={canWrite}
            page={page}
            pageSize={pageSize}
            total={total}
            onPageChange={handlePageChange}
            onCreate={openCreateModal}
            onEdit={openEditModal}
            onHistory={openHistoryModal}
            onDelete={handleDelete}
          />
        )}
      </Card>

      <CustomerFormModal open={isFormOpen} customer={editingCustomer} onCancel={closeFormModal} onSubmit={handleSave} />

      <CustomerHistoryModal open={Boolean(historyCustomer)} customer={historyCustomer} onCancel={closeHistoryModal} />

      <CustomerPosLookupModal open={isPosLookupOpen} onCancel={closePosLookup} />
    </div>
  )
}

export default CustomersPage
