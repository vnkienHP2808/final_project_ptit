import { useState } from 'react'
import { App } from 'antd'
import { ExclamationCircleOutlined } from '@ant-design/icons'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import taxCategoryService from '@/shared/services/tax-category.service'
import type { CreateTaxCategoryRequest, TaxCategory } from '@/shared/types/tax-category.type'
import { getErrorMessage } from '@/shared/utils/error.util'

interface UseTaxCategoryActionsOptions {
  onReload: () => void
  onGoToFirstPage: () => void
}

const useTaxCategoryActions = ({ onReload, onGoToFirstPage }: UseTaxCategoryActionsOptions) => {
  const { showSuccess, showError } = useNotificationHook()
  const { modal } = App.useApp()

  const [isFormOpen, setFormOpen] = useState(false)
  const [editingCategory, setEditingCategory] = useState<TaxCategory | null>(null)
  const [assignCategory, setAssignCategory] = useState<TaxCategory | null>(null)

  const openCreateModal = () => {
    setEditingCategory(null)
    setFormOpen(true)
  }

  const openEditModal = (category: TaxCategory) => {
    setEditingCategory(category)
    setFormOpen(true)
  }

  const closeFormModal = () => setFormOpen(false)
  const closeAssignModal = () => setAssignCategory(null)

  const handleSave = async (payload: CreateTaxCategoryRequest, id?: number) => {
    try {
      const response = id ? await taxCategoryService.update(id, payload) : await taxCategoryService.create(payload)
      showSuccess(response.data.message)
      if (!id) onGoToFirstPage()
      onReload()
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  const handleAssignProducts = async (productIds: number[]) => {
    if (!assignCategory) return false
    try {
      const response = await taxCategoryService.setTaxForProducts(assignCategory.id, { productIds })
      showSuccess(response.data.message)
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  const handleDelete = (category: TaxCategory) => {
    modal.confirm({
      title: `Xóa mức thuế "${category.name}"?`,
      icon: <ExclamationCircleOutlined />,
      content:
        'Nếu mức thuế đã được dùng cho sản phẩm hoặc hóa đơn, hệ thống sẽ chuyển sang ngừng hiệu lực từ hôm nay thay vì xóa cứng.',
      okText: 'Xóa',
      cancelText: 'Hủy',
      okButtonProps: { danger: true },
      onOk: async () => {
        try {
          const response = await taxCategoryService.remove(category.id)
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
  }
}

export default useTaxCategoryActions
