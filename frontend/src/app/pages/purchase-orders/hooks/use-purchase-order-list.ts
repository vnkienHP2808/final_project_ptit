import { useEffect, useState } from 'react'
import purchaseOrderService from '@/shared/services/purchase-order.service'
import type { PurchaseOrderListItem } from '@/shared/types/purchase-order.type'
import { getErrorMessage } from '@/shared/utils/error.util'

// Danh sách phiếu nhập có lọc theo nhà cung cấp và đúng một ngày nhập (theo API)
const usePurchaseOrderList = () => {
  const [orders, setOrders] = useState<PurchaseOrderListItem[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [pageSize, setPageSize] = useState(10)
  const [supplierId, setSupplierId] = useState<number | undefined>(undefined)
  const [date, setDate] = useState<string | undefined>(undefined)
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCancelled = false
    setIsLoading(true)
    setLoadError(null)

    const fetchOrders = async () => {
      try {
        const response = await purchaseOrderService.getList(page, pageSize, supplierId, date)
        if (isCancelled) return

        const result = response.data.data
        // Trang cuối bị xóa hết bản ghi thì lùi về trang còn dữ liệu
        if (result.content.length === 0 && page > 0 && result.totalPages > 0) {
          setPage(result.totalPages - 1)
          return
        }
        setOrders(result.content)
        setTotal(result.totalElements)
      } catch (error) {
        if (!isCancelled) setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchOrders()
    return () => {
      isCancelled = true
    }
  }, [page, pageSize, supplierId, date, reloadKey])

  const reload = () => setReloadKey((key) => key + 1)

  const handleSupplierChange = (value?: number) => {
    setSupplierId(value)
    setPage(0)
  }

  const handleDateChange = (value?: string) => {
    setDate(value)
    setPage(0)
  }

  const handleResetFilters = () => {
    setSupplierId(undefined)
    setDate(undefined)
    setPage(0)
  }

  const handlePageChange = (nextPage: number, nextSize: number) => {
    setPage(nextSize !== pageSize ? 0 : nextPage - 1)
    setPageSize(nextSize)
  }

  return {
    orders,
    total,
    page,
    pageSize,
    supplierId,
    date,
    isLoading,
    loadError,
    reload,
    handleSupplierChange,
    handleDateChange,
    handleResetFilters,
    handlePageChange,
    goToFirstPage: () => setPage(0)
  }
}

export default usePurchaseOrderList
