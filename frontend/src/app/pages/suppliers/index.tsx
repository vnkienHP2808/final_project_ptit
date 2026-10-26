import { useState } from 'react'
import { Alert, Button, Tabs } from 'antd'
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

const SuppliersPage = () => {
  const { user } = useAuthenHook()
  const [activeTab, setActiveTab] = useState('suppliers')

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

  const reloadAll = () => {
    supplierList.reload()
    debtList.reload()
  }

  const supplierTab = (
    <div className='flex flex-col gap-4'>
      <SupplierToolbar
        search={supplierList.search}
        status={supplierList.status}
        total={supplierList.total}
        onSearchChange={supplierList.handleSearchChange}
        onStatusChange={supplierList.handleStatusChange}
      />

      {supplierList.loadError ? (
        <Alert
          type='error'
          showIcon
          message='Không tải được danh sách nhà cung cấp'
          description={supplierList.loadError}
          action={
            <Button size='small' onClick={supplierList.reload}>
              Thử lại
            </Button>
          }
        />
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
    </div>
  )

  const debtTab = (
    <div className='flex flex-col gap-4'>
      <SupplierDebtToolbar
        search={debtList.search}
        total={debtList.total}
        onSearchChange={debtList.handleSearchChange}
      />

      {debtList.loadError ? (
        <Alert
          type='error'
          showIcon
          message='Không tải được danh sách công nợ'
          description={debtList.loadError}
          action={
            <Button size='small' onClick={debtList.reload}>
              Thử lại
            </Button>
          }
        />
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
    </div>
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
        activeKey={activeTab}
        onChange={setActiveTab}
        items={[
          { key: 'suppliers', label: 'Nhà cung cấp', children: supplierTab },
          ...(canManageDebt ? [{ key: 'debts', label: 'Công nợ phải trả', children: debtTab }] : [])
        ]}
      />

      <SupplierFormModal open={isFormOpen} supplier={editingSupplier} onCancel={closeFormModal} onSubmit={handleSave} />

      <SupplierHistoryModal open={Boolean(historySupplier)} supplier={historySupplier} onCancel={closeHistoryModal} />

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
