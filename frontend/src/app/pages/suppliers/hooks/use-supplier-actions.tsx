import { useState } from 'react'
import { App } from 'antd'
import { ExclamationCircleOutlined } from '@ant-design/icons'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import supplierService from '@/shared/services/supplier.service'
import type { CreateSupplierRequest, Supplier, SupplierRef, UpdateSupplierRequest } from '@/shared/types/supplier.type'
import { getErrorMessage } from '@/shared/utils/error.util'

interface UseSupplierActionsOptions {
  onReloadSuppliers: () => void
  onReloadDebts: () => void
  onGoToFirstPage: () => void
}

const useSupplierActions = ({ onReloadSuppliers, onReloadDebts, onGoToFirstPage }: UseSupplierActionsOptions) => {
  const { showSuccess, showError } = useNotificationHook()
  const { modal } = App.useApp()

  const [isFormOpen, setFormOpen] = useState(false)
  const [editingSupplier, setEditingSupplier] = useState<Supplier | null>(null)
  const [historySupplier, setHistorySupplier] = useState<SupplierRef | null>(null)
  const [debtSupplier, setDebtSupplier] = useState<SupplierRef | null>(null)
  const [paymentSupplier, setPaymentSupplier] = useState<SupplierRef | null>(null)
  const [openingSupplier, setOpeningSupplier] = useState<SupplierRef | null>(null)

  const openCreateModal = () => {
    setEditingSupplier(null)
    setFormOpen(true)
  }

  const openEditModal = (supplier: Supplier) => {
    setEditingSupplier(supplier)
    setFormOpen(true)
  }

  const closeFormModal = () => setFormOpen(false)
  const openHistoryModal = (supplier: SupplierRef) => setHistorySupplier(supplier)
  const closeHistoryModal = () => setHistorySupplier(null)
  const openDebtModal = (supplier: SupplierRef) => setDebtSupplier(supplier)
  const closeDebtModal = () => setDebtSupplier(null)
  const openPaymentModal = (supplier: SupplierRef) => setPaymentSupplier(supplier)
  const closePaymentModal = () => setPaymentSupplier(null)
  const openOpeningModal = (supplier: SupplierRef) => setOpeningSupplier(supplier)
  const closeOpeningModal = () => setOpeningSupplier(null)

  const handleSave = async (payload: CreateSupplierRequest | UpdateSupplierRequest, id?: number) => {
    try {
      const response = id
        ? await supplierService.update(id, payload as UpdateSupplierRequest)
        : await supplierService.create(payload as CreateSupplierRequest)
      showSuccess(response.data.message)
      if (!id) onGoToFirstPage()
      onReloadSuppliers()
      onReloadDebts()
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  const handleLock = (supplier: Supplier) => {
    modal.confirm({
      title: `Khóa nhà cung cấp "${supplier.name}"?`,
      icon: <ExclamationCircleOutlined />,
      content: 'Chỉ khóa được khi nhà cung cấp không còn công nợ. Sau khi khóa sẽ không thể tạo phiếu nhập mới.',
      okText: 'Khóa',
      cancelText: 'Hủy',
      okButtonProps: { danger: true },
      onOk: async () => {
        try {
          const response = await supplierService.lock(supplier.id)
          showSuccess(response.data.message)
          onReloadSuppliers()
          onReloadDebts()
        } catch (error) {
          showError(getErrorMessage(error))
        }
      }
    })
  }

  const handleUnlock = (supplier: Supplier) => {
    modal.confirm({
      title: `Mở khóa nhà cung cấp "${supplier.name}"?`,
      content: 'Nhà cung cấp sẽ có thể phát sinh phiếu nhập mới trở lại.',
      okText: 'Mở khóa',
      cancelText: 'Hủy',
      onOk: async () => {
        try {
          const response = await supplierService.unlock(supplier.id)
          showSuccess(response.data.message)
          onReloadSuppliers()
          onReloadDebts()
        } catch (error) {
          showError(getErrorMessage(error))
        }
      }
    })
  }

  const handlePaymentSaved = () => {
    closePaymentModal()
    closeDebtModal()
    onReloadSuppliers()
    onReloadDebts()
  }

  const handleOpeningSaved = () => {
    closeOpeningModal()
    closeDebtModal()
    onReloadSuppliers()
    onReloadDebts()
  }

  return {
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
  }
}

export default useSupplierActions
