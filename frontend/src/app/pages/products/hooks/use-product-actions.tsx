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
  const [detailProduct, setDetailProduct] = useState<ProductDetail | null>(null)
  const [loadingProductId, setLoadingProductId] = useState<number | null>(null)
  const [isPosLookupOpen, setPosLookupOpen] = useState(false)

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

  const openDetailModal = async (product: ProductSummary) => {
    setLoadingProductId(product.productId)
    try {
      const response = await productService.getDetail(product.productId)
      setDetailProduct(response.data.data)
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setLoadingProductId(null)
    }
  }

  const closeDetailModal = () => setDetailProduct(null)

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

  const handleDelete = async (product: ProductSummary) => {
    const isConfirmed = await confirm({
      title: `Xóa sản phẩm ${product.name}?`,
      description: 'Sản phẩm sẽ bị ẩn khỏi danh sách bán hàng. Không thể xóa sản phẩm hoặc biến thể còn tồn kho.',
      confirmText: 'Xóa sản phẩm',
      cancelText: 'Giữ lại',
      tone: 'danger'
    })
    if (!isConfirmed) return
    try {
      const response = await productService.remove(product.productId)
      showSuccess(response.data.message)
      onGoToFirstPage()
      onReload()
    } catch (error) {
      showError(getErrorMessage(error))
    }
  }

  const openPosLookup = () => setPosLookupOpen(true)
  const closePosLookup = () => setPosLookupOpen(false)

  return {
    isFormOpen,
    editingProduct,
    detailProduct,
    loadingProductId,
    isPosLookupOpen,
    openCreateModal,
    closeFormModal,
    openEditModal,
    openDetailModal,
    closeDetailModal,
    handleFormSubmit,
    handleDelete,
    openPosLookup,
    closePosLookup
  }
}

export default useProductActions
