import { useState } from 'react'
import { useConfirm } from '@/shared/design-system'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import categoryService from '@/shared/services/category.service'
import type { Category, CreateCategoryRequest } from '@/shared/types/category.type'
import { getErrorMessage } from '@/shared/utils/error.util'

interface UseCategoryActionsOptions {
  onReload: () => void
  onGoToFirstPage: () => void
  /** Báo cho trang Sản phẩm tải lại danh sách nhóm dùng ở bộ lọc và form sản phẩm */
  onChanged: () => void
}

const useCategoryActions = ({ onReload, onGoToFirstPage, onChanged }: UseCategoryActionsOptions) => {
  const { showSuccess, showError } = useNotificationHook()
  const confirm = useConfirm()

  const [isFormOpen, setFormOpen] = useState(false)
  const [editingCategory, setEditingCategory] = useState<Category | null>(null)

  const openCreateModal = () => {
    setEditingCategory(null)
    setFormOpen(true)
  }

  const openEditModal = (category: Category) => {
    setEditingCategory(category)
    setFormOpen(true)
  }

  const closeFormModal = () => setFormOpen(false)

  const handleSave = async (payload: CreateCategoryRequest, id?: number) => {
    try {
      const response = id ? await categoryService.update(id, payload) : await categoryService.create(payload)
      showSuccess(response.data.message)
      if (!id) onGoToFirstPage()
      onReload()
      onChanged()
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  const handleDelete = async (category: Category) => {
    const isConfirmed = await confirm({
      title: `Xóa nhóm hàng "${category.name}"?`,
      description:
        category.productCount > 0
          ? `Nhóm hàng đang có ${category.productCount} sản phẩm. Chuyển các sản phẩm sang nhóm khác trước khi xóa.`
          : 'Nhóm hàng sẽ bị xóa vĩnh viễn. Thao tác này không thể hoàn tác.',
      confirmText: 'Xóa',
      cancelText: 'Hủy',
      tone: 'danger'
    })
    if (!isConfirmed) return
    try {
      const response = await categoryService.remove(category.id)
      showSuccess(response.data.message)
      onReload()
      onChanged()
    } catch (error) {
      showError(getErrorMessage(error))
    }
  }

  return {
    isFormOpen,
    editingCategory,
    openCreateModal,
    openEditModal,
    closeFormModal,
    handleSave,
    handleDelete
  }
}

export default useCategoryActions
