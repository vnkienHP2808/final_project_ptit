import { useState } from 'react'
import { useConfirm } from '@/shared/design-system'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import productService from '@/shared/services/product.service'
import type {
  CreateProductRequest,
  ProductDetail,
  ProductSummary,
  UpdateProductRequest
} from '@/shared/types/product.type'
import { getErrorMessage } from '@/shared/utils/error.util'

interface UseProductActionsOptions {
  onReload: () => void
  onGoToFirstPage: () => void
}

interface ProductFormSubmission {
  payload: CreateProductRequest | UpdateProductRequest
  images: File[]
}

const useProductActions = ({ onReload, onGoToFirstPage }: UseProductActionsOptions) => {
  const { showSuccess, showError } = useNotificationHook()
  const confirm = useConfirm()

  const [isFormOpen, setFormOpen] = useState(false)
  const [editingProduct, setEditingProduct] = useState<ProductDetail | null>(null)
  const [loadingProductId, setLoadingProductId] = useState<number | null>(null)

  const openCreateModal = () => {
    setEditingProduct(null)
    setFormOpen(true)
  }

  const closeFormModal = () => {
    setFormOpen(false)
    setEditingProduct(null)
  }

  const openEditModal = async (product: ProductSummary) => {
    setLoadingProductId(product.productId)
    try {
      const response = await productService.getDetail(product.productId)
      setEditingProduct(response.data.data)
      setFormOpen(true)
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setLoadingProductId(null)
    }
  }

  const handleFormSubmit = async ({ payload, images }: ProductFormSubmission) => {
    try {
      const response = editingProduct
        ? await productService.update(editingProduct.productSumary.productId, payload as UpdateProductRequest, images)
        : await productService.create(payload as CreateProductRequest, images)
      showSuccess(`${response.data.message} · ${response.data.data.productSumary.name}`)
      onGoToFirstPage()
      onReload()
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  /** Trả về true khi đã xóa, để trang chi tiết quay về danh sách */
  const handleDelete = async (product: ProductSummary): Promise<boolean> => {
    const isConfirmed = await confirm({
      title: `Xóa sản phẩm ${product.name}?`,
      description: 'Sản phẩm sẽ bị ẩn khỏi danh sách bán hàng. Không thể xóa sản phẩm hoặc biến thể còn tồn kho.',
      confirmText: 'Xóa sản phẩm',
      cancelText: 'Giữ lại',
      tone: 'danger'
    })
    if (!isConfirmed) return false
    try {
      const response = await productService.remove(product.productId)
      showSuccess(response.data.message)
      onGoToFirstPage()
      onReload()
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  return {
    isFormOpen,
    editingProduct,
    loadingProductId,
    openCreateModal,
    closeFormModal,
    openEditModal,
    handleFormSubmit,
    handleDelete
  }
}

export default useProductActions
