import { useState } from 'react'
import { App } from 'antd'
import { ExclamationCircleOutlined } from '@ant-design/icons'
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
  const { modal } = App.useApp()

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

  const handleDelete = (customer: Customer) => {
    modal.confirm({
      title: `Xóa khách hàng "${customer.name}"?`,
      icon: <ExclamationCircleOutlined />,
      content: 'Khách hàng sẽ bị xóa mềm và không còn hiển thị trong danh sách. Lịch sử hóa đơn vẫn được giữ lại.',
      okText: 'Xóa',
      cancelText: 'Hủy',
      okButtonProps: { danger: true },
      onOk: async () => {
        try {
          const response = await customerService.remove(customer.id)
          showSuccess(response.data.message)
          onReload()
        } catch (error) {
          showError(getErrorMessage(error))
        }
      }
    })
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
