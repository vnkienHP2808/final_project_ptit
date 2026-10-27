import { useState, useEffect } from 'react';
import { App } from 'antd'
import { CheckCircleOutlined, ExclamationCircleOutlined } from '@ant-design/icons'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import invoiceService from '@/shared/services/invoice.service'
import type { InitTransferResponse, InvoiceDetail, InvoiceSummary } from '@/shared/types/invoice.type'
import { getErrorMessage } from '@/shared/utils/error.util'

interface UseInvoiceActionsOptions {
  onReload: () => void
}

const useInvoiceActions = ({ onReload }: UseInvoiceActionsOptions) => {
  const { showSuccess, showError } = useNotificationHook()
  const { modal } = App.useApp()

  const [isPosOpen, setPosOpen] = useState(false)
  const [detailInvoice, setDetailInvoice] = useState<InvoiceDetail | null>(null)
  const [transferInfo, setTransferInfo] = useState<InitTransferResponse | null>(null)
  const [loadingInvoiceId, setLoadingInvoiceId] = useState<number | null>(null)
  const [pollTimer, setPollTimer] = useState<ReturnType<typeof setInterval> | null>(null)

  const openPos = () => setPosOpen(true)
  const closePos = () => setPosOpen(false)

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
    if (pollTimer) {
      clearInterval(pollTimer)
      setPollTimer(null)
    }
  }

  // Kiểm tra trạng thái thanh toán qua polling khi modal QR đang mở
  useEffect(() => {
    if (!transferInfo) {
      if (pollTimer) {
        clearInterval(pollTimer)
        setPollTimer(null)
      }
      return
    }

    const timer = setInterval(async () => {
      try {
        const response = await invoiceService.getDetail(transferInfo.invoiceId)
        const status = response.data.data.status
        if (status === 'COMPLETED') {
          clearInterval(timer)
          setPollTimer(null)
          showSuccess('Khách đã thanh toán thành công')
          setTransferInfo(null)
          setDetailInvoice(response.data.data)
          onReload()
        }
      } catch {
        // Bỏ qua lỗi tạm thời, tiếp tục polling
      }
    }, 5000)

    setPollTimer(timer)
    return () => clearInterval(timer)
  }, [transferInfo])

  const handleConfirmTransfer = (id: number) => {
    modal.confirm({
      title: 'Xác nhận đã nhận đủ tiền chuyển khoản?',
      icon: <CheckCircleOutlined className='text-emerald-500' />,
      content: 'Hóa đơn sẽ chuyển sang Hoàn tất, trừ tồn kho và cộng điểm cho khách hàng.',
      okText: 'Xác nhận đã nhận tiền',
      cancelText: 'Chưa nhận được',
      onOk: async () => {
        setLoadingInvoiceId(id)
        try {
          const response = await invoiceService.confirmTransfer(id)
          showSuccess(response.data.message)
          setTransferInfo(null)
          if (pollTimer) {
            clearInterval(pollTimer)
            setPollTimer(null)
          }
          setDetailInvoice(response.data.data)
          onReload()
        } catch (error) {
          showError(getErrorMessage(error))
        } finally {
          setLoadingInvoiceId(null)
        }
      }
    })
  }

  const handleCancelTransfer = (id: number) => {
    modal.confirm({
      title: 'Hủy hóa đơn chờ chuyển khoản?',
      icon: <ExclamationCircleOutlined className='text-rose-500' />,
      content: 'Tồn kho không bị trừ. Nếu tiền đã về trước đó, giao dịch ngân hàng sẽ được đánh dấu cần hoàn tiền.',
      okText: 'Hủy hóa đơn',
      cancelText: 'Giữ lại',
      okButtonProps: { danger: true },
      onOk: async () => {
        setLoadingInvoiceId(id)
        try {
          const response = await invoiceService.cancelTransfer(id)
          showSuccess(response.data.message)
          setTransferInfo(null)
          if (pollTimer) {
            clearInterval(pollTimer)
            setPollTimer(null)
          }
          setDetailInvoice(null)
          onReload()
        } catch (error) {
          showError(getErrorMessage(error))
        } finally {
          setLoadingInvoiceId(null)
        }
      }
    })
  }

  return {
    isPosOpen,
    detailInvoice,
    transferInfo,
    loadingInvoiceId,
    openPos,
    closePos,
    openDetail,
    closeDetail,
    handleCashCreated,
    handleTransferCreated,
    closeTransfer,
    handleConfirmTransfer,
    handleCancelTransfer
  }
}

export default useInvoiceActions
