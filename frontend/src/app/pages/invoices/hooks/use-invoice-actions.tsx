import { useEffect, useState } from 'react'
import { useConfirm } from '@/shared/design-system'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import invoiceService from '@/shared/services/invoice.service'
import type { InitTransferResponse, InvoiceDetail, InvoiceSummary } from '@/shared/types/invoice.type'
import { getErrorMessage } from '@/shared/utils/error.util'

interface UseInvoiceActionsOptions {
  onReload: () => void
}

const useInvoiceActions = ({ onReload }: UseInvoiceActionsOptions) => {
  const { showSuccess, showError } = useNotificationHook()
  const confirm = useConfirm()

  const [isPosOpen, setPosOpen] = useState(false)
  const [detailInvoice, setDetailInvoice] = useState<InvoiceDetail | null>(null)
  const [transferInfo, setTransferInfo] = useState<InitTransferResponse | null>(null)
  const [loadingInvoiceId, setLoadingInvoiceId] = useState<number | null>(null)
  // Hóa đơn bán đang lập phiếu trả; null = modal trả hàng đang đóng
  const [returnSource, setReturnSource] = useState<{ id: number; code: string } | null>(null)

  const openPos = () => setPosOpen(true)
  const closePos = () => setPosOpen(false)

  // Mở từ bảng hoặc từ chi tiết; đóng chi tiết để chỉ còn một modal thao tác
  const openReturn = (invoice: { id: number; code: string }) => {
    setDetailInvoice(null)
    setReturnSource({ id: invoice.id, code: invoice.code })
  }

  const closeReturn = () => setReturnSource(null)

  const openDetail = async (invoice: InvoiceSummary) => {
    setLoadingInvoiceId(invoice.id)
    try {
      const response = await invoiceService.getDetail(invoice.id)
      setDetailInvoice(response.data.data)
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setLoadingInvoiceId(null)
    }
  }

  const closeDetail = () => setDetailInvoice(null)

  // Trả hàng xong mở luôn phiếu trả vừa tạo để xem/in
  const handleReturnCreated = (detail: InvoiceDetail) => {
    setReturnSource(null)
    setDetailInvoice(detail)
    onReload()
  }

  // Bán tiền mặt xong mở luôn chi tiết để in/xem lại bill
  const handleCashCreated = (detail: InvoiceDetail) => {
    setPosOpen(false)
    setDetailInvoice(detail)
    onReload()
  }

  // Chuyển khoản: đóng POS, mở modal QR để xác nhận hoặc hủy
  const handleTransferCreated = (info: InitTransferResponse) => {
    setPosOpen(false)
    setTransferInfo(info)
    onReload()
  }

  const closeTransfer = () => {
    setTransferInfo(null)
  }

  // Kiểm tra trạng thái thanh toán qua polling khi modal QR đang mở
  useEffect(() => {
    if (!transferInfo) return

    const timer = setInterval(async () => {
      try {
        const response = await invoiceService.getDetail(transferInfo.invoiceId)
        const status = response.data.data.status
        if (status === 'COMPLETED') {
          clearInterval(timer)
          showSuccess('Khách đã thanh toán thành công')
          setTransferInfo(null)
          setDetailInvoice(response.data.data)
          onReload()
        }
      } catch {
        // Bỏ qua lỗi tạm thời, tiếp tục polling
      }
    }, 5000)

    return () => clearInterval(timer)
  }, [transferInfo, onReload, showSuccess])

  const handleConfirmTransfer = async (id: number) => {
    const ok = await confirm({
      title: 'Xác nhận đã nhận đủ tiền chuyển khoản?',
      description: 'Hóa đơn sẽ chuyển sang Hoàn tất, trừ tồn kho và cộng điểm cho khách hàng.',
      confirmText: 'Xác nhận đã nhận tiền',
      cancelText: 'Chưa nhận được'
    })
    if (!ok) return

    setLoadingInvoiceId(id)
    try {
      const response = await invoiceService.confirmTransfer(id)
      showSuccess(response.data.message)
      setTransferInfo(null)
      setDetailInvoice(response.data.data)
      onReload()
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setLoadingInvoiceId(null)
    }
  }

  const handleCancelTransfer = async (id: number) => {
    const ok = await confirm({
      title: 'Hủy hóa đơn chờ chuyển khoản?',
      description: 'Tồn kho không bị trừ. Nếu tiền đã về trước đó, giao dịch ngân hàng sẽ được đánh dấu cần hoàn tiền.',
      confirmText: 'Hủy hóa đơn',
      cancelText: 'Giữ lại',
      tone: 'danger'
    })
    if (!ok) return

    setLoadingInvoiceId(id)
    try {
      const response = await invoiceService.cancelTransfer(id)
      showSuccess(response.data.message)
      setTransferInfo(null)
      setDetailInvoice(null)
      onReload()
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setLoadingInvoiceId(null)
    }
  }

  return {
    isPosOpen,
    detailInvoice,
    transferInfo,
    loadingInvoiceId,
    returnSource,
    openPos,
    closePos,
    openDetail,
    closeDetail,
    openReturn,
    closeReturn,
    handleReturnCreated,
    handleCashCreated,
    handleTransferCreated,
    closeTransfer,
    handleConfirmTransfer,
    handleCancelTransfer
  }
}

export default useInvoiceActions
