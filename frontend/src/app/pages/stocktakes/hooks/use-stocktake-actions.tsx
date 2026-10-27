import { useState } from 'react'
import { App } from 'antd'
import { CheckCircleOutlined, DeleteOutlined, SendOutlined } from '@ant-design/icons'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import stocktakeService from '@/shared/services/stocktake.service'
import type { CreateStocktakeRequest, StocktakeSummary } from '@/shared/types/stocktake.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { STOCKTAKE_STATUS_META } from '../stocktake.util'

interface UseStocktakeActionsOptions {
  onReload: () => void
  onGoToFirstPage: () => void
}

const useStocktakeActions = ({ onReload, onGoToFirstPage }: UseStocktakeActionsOptions) => {
  const { showSuccess, showError } = useNotificationHook()
  const { modal } = App.useApp()

  const [isCreateOpen, setCreateOpen] = useState(false)
  const [detailId, setDetailId] = useState<number | null>(null)
  const [detailVersion, setDetailVersion] = useState(0)
  const [rejectTarget, setRejectTarget] = useState<StocktakeSummary | null>(null)

  const openCreate = () => setCreateOpen(true)
  const closeCreate = () => setCreateOpen(false)

  const notifyChanged = () => {
    onReload()
    setDetailVersion((version) => version + 1)
  }

  const handleCreate = async (payload: CreateStocktakeRequest) => {
    try {
      const response = await stocktakeService.create(payload)
      showSuccess(response.data.message)
      setCreateOpen(false)
      onGoToFirstPage()
      onReload()
      setDetailId(response.data.data.stocktakeResponse.id)
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  const openDetail = (stocktake: StocktakeSummary) => setDetailId(stocktake.id)
  const closeDetail = () => setDetailId(null)

  const handleSubmit = (id: number) => {
    modal.confirm({
      title: 'Gửi phiếu kiểm kê để duyệt?',
      icon: <SendOutlined className='text-sky-500' />,
      content: 'Sau khi gửi, phiếu sẽ chuyển sang Chờ duyệt và không thể sửa số đếm nữa.',
      okText: 'Gửi duyệt',
      cancelText: 'Để sau',
      onOk: async () => {
        try {
          const response = await stocktakeService.submit(id)
          showSuccess(response.data.message)
          notifyChanged()
        } catch (error) {
          showError(getErrorMessage(error))
          throw error
        }
      }
    })
  }

  const handleDelete = (stocktake: StocktakeSummary) => {
    modal.confirm({
      title: `Xóa phiếu kiểm kê ${stocktake.code}?`,
      icon: <DeleteOutlined className='text-rose-500' />,
      content: 'Phiếu nháp và toàn bộ số đếm đã nhập sẽ bị xóa vĩnh viễn.',
      okText: 'Xóa phiếu',
      cancelText: 'Giữ lại',
      okButtonProps: { danger: true },
      onOk: async () => {
        try {
          const response = await stocktakeService.remove(stocktake.id)
          showSuccess(response.data.message)
          if (detailId === stocktake.id) closeDetail()
          notifyChanged()
        } catch (error) {
          showError(getErrorMessage(error))
          throw error
        }
      }
    })
  }

  const handleApprove = (id: number) => {
    modal.confirm({
      title: 'Duyệt phiếu kiểm kê?',
      icon: <CheckCircleOutlined className='text-emerald-500' />,
      content: 'Tồn kho sẽ được điều chỉnh theo chênh lệch thực tế - hệ thống của từng biến thể đã nhập.',
      okText: 'Duyệt và điều chỉnh tồn',
      cancelText: 'Hủy',
      onOk: async () => {
        try {
          const response = await stocktakeService.approve(id)
          showSuccess(response.data.message)
          notifyChanged()
        } catch (error) {
          showError(getErrorMessage(error))
          throw error
        }
      }
    })
  }

  const openReject = (stocktake: StocktakeSummary) => setRejectTarget(stocktake)
  const closeReject = () => setRejectTarget(null)

  const handleReject = async (reason: string) => {
    if (!rejectTarget) return false
    try {
      const response = await stocktakeService.reject(rejectTarget.id, { reason })
      showSuccess(response.data.message)
      setRejectTarget(null)
      notifyChanged()
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  // Dùng cho tiêu đề modal từ chối, tránh phải truyền cả object sang component con
  const rejectTitle = rejectTarget
    ? `Từ chối phiếu ${rejectTarget.code} · ${STOCKTAKE_STATUS_META[rejectTarget.status].label}`
    : 'Từ chối phiếu kiểm kê'

  return {
    isCreateOpen,
    detailId,
    detailVersion,
    rejectTarget,
    rejectTitle,
    openCreate,
    closeCreate,
    handleCreate,
    openDetail,
    closeDetail,
    handleSubmit,
    handleApprove,
    handleDelete,
    openReject,
    closeReject,
    handleReject,
    notifyChanged
  }
}

export default useStocktakeActions
