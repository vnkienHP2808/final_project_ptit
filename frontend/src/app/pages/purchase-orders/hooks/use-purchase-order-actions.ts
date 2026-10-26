import { useState } from 'react'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import purchaseOrderService from '@/shared/services/purchase-order.service'
import type { ImportProductRequest, PurchaseOrderListItem } from '@/shared/types/purchase-order.type'
import { getErrorMessage } from '@/shared/utils/error.util'

interface UsePurchaseOrderActionsOptions {
  onReload: () => void
  onGoToFirstPage: () => void
}

const usePurchaseOrderActions = ({ onReload, onGoToFirstPage }: UsePurchaseOrderActionsOptions) => {
  const { showSuccess, showError } = useNotificationHook()

  const [isCreateOpen, setCreateOpen] = useState(false)
  const [detailOrder, setDetailOrder] = useState<PurchaseOrderListItem | null>(null)

  const openCreateModal = () => setCreateOpen(true)
  const closeCreateModal = () => setCreateOpen(false)
  const openDetailModal = (order: PurchaseOrderListItem) => setDetailOrder(order)
  const closeDetailModal = () => setDetailOrder(null)

  // Tạo phiếu nhập; trả về true để modal biết có thể đóng khi thành công
  const handleCreate = async (payload: ImportProductRequest) => {
    try {
      const response = await purchaseOrderService.importProduct(payload)
      showSuccess(`${response.data.message} · ${response.data.data.code}`)
      onGoToFirstPage()
      onReload()
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  return {
    isCreateOpen,
    detailOrder,
    openCreateModal,
    closeCreateModal,
    openDetailModal,
    closeDetailModal,
    handleCreate
  }
}

export default usePurchaseOrderActions
