import { useState } from 'react'
import { useConfirm } from '@/shared/design-system'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import customerService from '@/shared/services/customer.service'
import type { CreateCustomerRequest, Customer, UpdateCustomerRequest } from '@/shared/types/customer.type'
import { getErrorMessage } from '@/shared/utils/error.util'

interface UseCustomerActionsOptions {
  onReload: () => void
  onGoToFirstPage: () => void
}

const useCustomerActions = ({ onReload, onGoToFirstPage }: UseCustomerActionsOptions) => {
  const { showSuccess, showError } = useNotificationHook()
  const confirm = useConfirm()

  const [isFormOpen, setFormOpen] = useState(false)
  const [editingCustomer, setEditingCustomer] = useState<Customer | null>(null)
  const [historyCustomer, setHistoryCustomer] = useState<Customer | null>(null)
  const [isPosLookupOpen, setPosLookupOpen] = useState(false)

  const openCreateModal = () => {
    setEditingCustomer(null)
    setFormOpen(true)
  }

  const openEditModal = (customer: Customer) => {
    setEditingCustomer(customer)
    setFormOpen(true)
  }

  const closeFormModal = () => setFormOpen(false)
  const openHistoryModal = (customer: Customer) => setHistoryCustomer(customer)
  const closeHistoryModal = () => setHistoryCustomer(null)
  const openPosLookup = () => setPosLookupOpen(true)
  const closePosLookup = () => setPosLookupOpen(false)

  const handleSave = async (payload: CreateCustomerRequest | UpdateCustomerRequest, id?: number) => {
    try {
      const response = id
        ? await customerService.update(id, payload as UpdateCustomerRequest)
        : await customerService.create(payload as CreateCustomerRequest)
      showSuccess(response.data.message)
      if (!id) onGoToFirstPage()
      onReload()
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  // Hỏi xác nhận bằng hộp thoại của design system; bấm Hủy, Esc hoặc ra ngoài thì không xóa
  const handleDelete = async (customer: Customer) => {
    const isConfirmed = await confirm({
      title: `Xóa khách hàng "${customer.name}"?`,
      description: 'Khách hàng sẽ bị xóa mềm và không còn hiển thị trong danh sách. Lịch sử hóa đơn vẫn được giữ lại.',
      confirmText: 'Xóa',
      cancelText: 'Hủy',
      tone: 'danger'
    })
    if (!isConfirmed) return

    try {
      const response = await customerService.remove(customer.id)
      showSuccess(response.data.message)
      onReload()
    } catch (error) {
      showError(getErrorMessage(error))
    }
  }

  return {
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
  }
}

export default useCustomerActions
