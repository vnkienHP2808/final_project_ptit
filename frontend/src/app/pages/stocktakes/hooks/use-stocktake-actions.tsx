import { useState } from 'react'
import { useConfirm } from '@/shared/design-system'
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
  const confirm = useConfirm()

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

  // Hỏi xác nhận bằng hộp thoại của design system; Hủy, Esc hoặc bấm ra ngoài thì không làm gì
  const handleSubmit = async (id: number) => {
    const isConfirmed = await confirm({
      title: 'Gửi phiếu kiểm kê để duyệt?',
      description: 'Sau khi gửi, phiếu sẽ chuyển sang Chờ duyệt và không thể sửa số đếm nữa.',
      confirmText: 'Gửi duyệt',
      cancelText: 'Để sau'
    })
    if (!isConfirmed) return

    try {
      const response = await stocktakeService.submit(id)
      showSuccess(response.data.message)
      notifyChanged()
    } catch (error) {
      showError(getErrorMessage(error))
    }
  }

  const handleDelete = async (stocktake: StocktakeSummary) => {
    const isConfirmed = await confirm({
      title: `Xóa phiếu kiểm kê ${stocktake.code}?`,
      description: 'Phiếu nháp và toàn bộ số đếm đã nhập sẽ bị xóa vĩnh viễn.',
      confirmText: 'Xóa phiếu',
      cancelText: 'Giữ lại',
      tone: 'danger'
    })
    if (!isConfirmed) return

    try {
      const response = await stocktakeService.remove(stocktake.id)
      showSuccess(response.data.message)
      // Đóng chi tiết nếu đang xem đúng phiếu vừa xóa (đọc lại state mới nhất, không dùng giá trị lúc mở hộp)
      setDetailId((current) => (current === stocktake.id ? null : current))
      notifyChanged()
    } catch (error) {
      showError(getErrorMessage(error))
    }
  }

  const handleApprove = async (id: number) => {
    const isConfirmed = await confirm({
      title: 'Duyệt phiếu kiểm kê?',
      description: 'Tồn kho sẽ được điều chỉnh theo chênh lệch thực tế - hệ thống của từng biến thể đã nhập.',
      confirmText: 'Duyệt và điều chỉnh tồn',
      cancelText: 'Hủy'
    })
    if (!isConfirmed) return

    try {
      const response = await stocktakeService.approve(id)
      showSuccess(response.data.message)
      notifyChanged()
    } catch (error) {
      showError(getErrorMessage(error))
    }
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
