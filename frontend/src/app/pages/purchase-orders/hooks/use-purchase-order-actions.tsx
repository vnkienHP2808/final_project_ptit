import { useState } from 'react'
import { App } from 'antd'
import { CheckCircleOutlined, ExclamationCircleOutlined } from '@ant-design/icons'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import purchaseOrderService from '@/shared/services/purchase-order.service'
import type {
  ImportProductRequest,
  PurchaseOrderDetail,
  PurchaseOrderListItem,
  UpdatePurchaseOrderRequest
} from '@/shared/types/purchase-order.type'
import { getErrorMessage } from '@/shared/utils/error.util'

interface UsePurchaseOrderActionsOptions {
  onReload: () => void
  onGoToFirstPage: () => void
}

const usePurchaseOrderActions = ({ onReload, onGoToFirstPage }: UsePurchaseOrderActionsOptions) => {
  const { showSuccess, showError } = useNotificationHook()
  const { modal } = App.useApp()

  const [isCreateOpen, setCreateOpen] = useState(false)
  const [editingOrder, setEditingOrder] = useState<PurchaseOrderDetail | null>(null)
  const [detailOrder, setDetailOrder] = useState<PurchaseOrderListItem | null>(null)
  const [loadingActionId, setLoadingActionId] = useState<number | null>(null)

  const openCreateModal = () => {
    setEditingOrder(null)
    setCreateOpen(true)
  }
  const closeFormModal = () => {
    setCreateOpen(false)
    setEditingOrder(null)
  }
  const openDetailModal = (order: PurchaseOrderListItem) => setDetailOrder(order)
  const closeDetailModal = () => setDetailOrder(null)

  // API chi tiết mới có đủ items để nạp lại form sửa
  const openEditModal = async (order: PurchaseOrderListItem) => {
    setLoadingActionId(order.id)
    try {
      const response = await purchaseOrderService.getDetail(order.id)
      setEditingOrder(response.data.data)
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setLoadingActionId(null)
    }
  }

  // Tạo mới hoặc cập nhật tùy đang mở form nào; trả về true để modal biết có thể đóng
  const handleFormSubmit = async (payload: ImportProductRequest | UpdatePurchaseOrderRequest) => {
    try {
      const response = editingOrder
        ? await purchaseOrderService.update(editingOrder.id, payload as UpdatePurchaseOrderRequest)
        : await purchaseOrderService.importProduct(payload as ImportProductRequest)
      showSuccess(`${response.data.message} · ${response.data.data.code}`)
      onGoToFirstPage()
      onReload()
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  const handleComplete = (order: PurchaseOrderListItem) => {
    modal.confirm({
      title: `Chốt phiếu nhập ${order.code}?`,
      icon: <CheckCircleOutlined className='text-emerald-500' />,
      content: 'Phiếu sẽ chuyển sang Hoàn tất, tăng tồn kho, cập nhật giá vốn trung bình và ghi công nợ nhà cung cấp.',
      okText: 'Chốt phiếu',
      cancelText: 'Hủy',
      onOk: async () => {
        setLoadingActionId(order.id)
        try {
          const response = await purchaseOrderService.complete(order.id)
          showSuccess(`${response.data.message} · ${response.data.data.code}`)
          onReload()
        } catch (error) {
          showError(getErrorMessage(error))
        } finally {
          setLoadingActionId(null)
        }
      }
    })
  }

  const handleCancel = (order: PurchaseOrderListItem) => {
    modal.confirm({
      title: `Hủy phiếu nhập ${order.code}?`,
      icon: <ExclamationCircleOutlined className='text-rose-500' />,
      content: 'Phiếu nháp sẽ chuyển sang Đã hủy. Hành động này không thể hoàn tác.',
      okText: 'Hủy phiếu',
      cancelText: 'Giữ lại',
      okButtonProps: { danger: true },
      onOk: async () => {
        setLoadingActionId(order.id)
        try {
          const response = await purchaseOrderService.cancel(order.id)
          showSuccess(`${response.data.message} · ${response.data.data.code}`)
          onReload()
        } catch (error) {
          showError(getErrorMessage(error))
        } finally {
          setLoadingActionId(null)
        }
      }
    })
  }

  return {
    isCreateOpen,
    editingOrder,
    detailOrder,
    loadingActionId,
    openCreateModal,
    closeFormModal,
    openDetailModal,
    closeDetailModal,
    openEditModal,
    handleFormSubmit,
    handleComplete,
    handleCancel
  }
}

export default usePurchaseOrderActions
