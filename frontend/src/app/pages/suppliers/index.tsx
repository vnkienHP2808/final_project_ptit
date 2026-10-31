import { useState } from 'react'
import { Alert, Button, Card, Tabs } from '@/shared/design-system'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import { SUPPLIER_DEBT_ROLES, SUPPLIER_READ_ROLES, SUPPLIER_WRITE_ROLES } from '@/shared/constants/menu.constant'
import SupplierHeader from './components/supplier-header'
import SupplierToolbar from './components/supplier-toolbar'
import SupplierTable from './components/supplier-table'
import SupplierFormModal from './components/supplier-form-modal'
import SupplierHistoryModal from './components/supplier-history-modal'
import SupplierDebtToolbar from './components/supplier-debt-toolbar'
import SupplierDebtTable from './components/supplier-debt-table'
import SupplierDebtDetailModal from './components/supplier-debt-detail-modal'
import SupplierPaymentModal from './components/supplier-payment-modal'
import SupplierOpeningPaymentModal from './components/supplier-opening-payment-modal'
import useSupplierList from './hooks/use-supplier-list'
import useSupplierDebtList from './hooks/use-supplier-debt-list'
import useSupplierActions from './hooks/use-supplier-actions'

const SUPPLIERS_TAB = 'suppliers'
const DEBTS_TAB = 'debts'

const SuppliersPage = () => {
  const { user } = useAuthenHook()
  const [activeTab, setActiveTab] = useState(SUPPLIERS_TAB)

  const supplierList = useSupplierList()
  const debtList = useSupplierDebtList()

  const {
    isFormOpen,
    editingSupplier,
    historySupplier,
    debtSupplier,
    paymentSupplier,
    openingSupplier,
    openCreateModal,
    openEditModal,
    closeFormModal,
    openHistoryModal,
    closeHistoryModal,
    openDebtModal,
    closeDebtModal,
    openPaymentModal,
    closePaymentModal,
    openOpeningModal,
    closeOpeningModal,
    handleSave,
    handleLock,
    handleUnlock,
    handlePaymentSaved,
    handleOpeningSaved
  } = useSupplierActions({
    onReloadSuppliers: supplierList.reload,
    onReloadDebts: debtList.reload,
    onGoToFirstPage: supplierList.goToFirstPage
  })

  const canWrite = user?.roles.some((role) => SUPPLIER_WRITE_ROLES.includes(role)) ?? false
  const canManageDebt = user?.roles.some((role) => SUPPLIER_DEBT_ROLES.includes(role)) ?? false
  const canRead = user?.roles.some((role) => SUPPLIER_READ_ROLES.includes(role)) ?? false

  // Tab công nợ chỉ có với kế toán và chủ cửa hàng
  const currentTab = activeTab === DEBTS_TAB && canManageDebt ? DEBTS_TAB : SUPPLIERS_TAB

  const reloadAll = () => {
    supplierList.reload()
    debtList.reload()
  }

  // Thanh lọc, bảng và phân trang chung một thẻ flush theo quy ước của design system
  const supplierTab = (
    <Card flush title='Danh sách nhà cung cấp' icon='shop'>
      <SupplierToolbar
        search={supplierList.search}
        status={supplierList.status}
        total={supplierList.total}
        onSearchChange={supplierList.handleSearchChange}
        onStatusChange={supplierList.handleStatusChange}
      />

      {supplierList.loadError ? (
        <div className='p-[18px]'>
          <Alert
            tone='danger'
            title='Không tải được danh sách nhà cung cấp'
            actions={
              <Button size='sm' icon='reload' onClick={supplierList.reload}>
                Thử lại
              </Button>
            }
          >
            {supplierList.loadError}
          </Alert>
        </div>
      ) : (
        <SupplierTable
          data={supplierList.suppliers}
          isLoading={supplierList.isLoading}
          canWrite={canWrite}
          page={supplierList.page}
          pageSize={supplierList.pageSize}
          total={supplierList.total}
          onPageChange={supplierList.handlePageChange}
          onCreate={openCreateModal}
          onEdit={openEditModal}
          onHistory={openHistoryModal}
          onLock={handleLock}
          onUnlock={handleUnlock}
        />
      )}
    </Card>
  )

  const debtTab = (
    <Card flush title='Công nợ phải trả' icon='wallet'>
      <SupplierDebtToolbar
        search={debtList.search}
        total={debtList.total}
        onSearchChange={debtList.handleSearchChange}
      />

      {debtList.loadError ? (
        <div className='p-[18px]'>
          <Alert
            tone='danger'
            title='Không tải được danh sách công nợ'
            actions={
              <Button size='sm' icon='reload' onClick={debtList.reload}>
                Thử lại
              </Button>
            }
          >
            {debtList.loadError}
          </Alert>
        </div>
      ) : (
        <SupplierDebtTable
          data={debtList.debts}
          isLoading={debtList.isLoading}
          page={debtList.page}
          pageSize={debtList.pageSize}
          total={debtList.total}
          onPageChange={debtList.handlePageChange}
          onDetail={openDebtModal}
        />
      )}
    </Card>
  )

  return (
    <div className='mx-auto flex max-w-6xl flex-col gap-5'>
      <SupplierHeader
        isLoading={supplierList.isLoading || debtList.isLoading}
        canWrite={canWrite && canRead}
        onReload={reloadAll}
        onCreate={openCreateModal}
      />

      <Tabs
        value={currentTab}
        onChange={setActiveTab}
        tabs={[
          { value: SUPPLIERS_TAB, label: 'Nhà cung cấp' },
          ...(canManageDebt ? [{ value: DEBTS_TAB, label: 'Công nợ phải trả' }] : [])
        ]}
      />

      {currentTab === DEBTS_TAB ? debtTab : supplierTab}

      <SupplierFormModal open={isFormOpen} supplier={editingSupplier} onCancel={closeFormModal} onSubmit={handleSave} />

      <SupplierHistoryModal open={Boolean(historySupplier)} supplier={historySupplier} onCancel={closeHistoryModal} />

      {/* Hộp trả tiền mở chồng lên hộp chi tiết công nợ: Esc chỉ đóng lớp trên cùng */}
      <SupplierDebtDetailModal
        open={Boolean(debtSupplier)}
        supplier={debtSupplier}
        onCancel={closeDebtModal}
        onPayOrder={openPaymentModal}
        onPayOpening={openOpeningModal}
      />

      <SupplierPaymentModal
        open={Boolean(paymentSupplier)}
        supplier={paymentSupplier}
        onCancel={closePaymentModal}
        onSuccess={handlePaymentSaved}
      />

      <SupplierOpeningPaymentModal
        open={Boolean(openingSupplier)}
        supplier={openingSupplier}
        onCancel={closeOpeningModal}
        onSuccess={handleOpeningSaved}
      />
    </div>
  )
}

export default SuppliersPage
