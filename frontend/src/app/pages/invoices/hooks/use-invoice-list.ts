import { useCallback, useEffect, useState } from 'react'
import invoiceService from '@/shared/services/invoice.service'
import type { InvoiceListFilters, InvoiceSummary } from '@/shared/types/invoice.type'
import { getErrorMessage } from '@/shared/utils/error.util'

const useInvoiceList = () => {
  const [invoices, setInvoices] = useState<InvoiceSummary[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [pageSize, setPageSize] = useState(10)
  const [filters, setFilters] = useState<InvoiceListFilters>({})
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCancelled = false
    setIsLoading(true)
    setLoadError(null)

    const fetchInvoices = async () => {
      try {
        const response = await invoiceService.getList(page, pageSize, filters)
        if (isCancelled) return

        const result = response.data.data
        if (result.content.length === 0 && page > 0 && result.totalPages > 0) {
          setPage(result.totalPages - 1)
          return
        }
        setInvoices(result.content)
        setTotal(result.totalElements)
      } catch (error) {
        if (!isCancelled) setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchInvoices()
    return () => {
      isCancelled = true
    }
  }, [page, pageSize, filters, reloadKey])

  const reload = useCallback(() => setReloadKey((key) => key + 1), [])

  const applyFilters = (next: InvoiceListFilters) => {
    setFilters(next)
    setPage(0)
  }

  // Cập nhật từng phần bộ lọc, bỏ hẳn key khi người dùng xóa điều kiện
  const updateFilters = (patch: Partial<InvoiceListFilters>) => {
    setFilters((current) => {
      const next: InvoiceListFilters = { ...current, ...patch }
      ;(Object.keys(next) as (keyof InvoiceListFilters)[]).forEach((key) => {
        if (next[key] === undefined || next[key] === null) delete next[key]
      })
      return next
    })
    setPage(0)
  }

  const resetFilters = () => {
    setFilters({})
    setPage(0)
  }

  const handlePageChange = (nextPage: number, nextSize: number) => {
    setPage(nextSize !== pageSize ? 0 : nextPage - 1)
    setPageSize(nextSize)
  }

  return {
    invoices,
    total,
    page,
    pageSize,
    filters,
    isLoading,
    loadError,
    reload,
    applyFilters,
    updateFilters,
    resetFilters,
    handlePageChange,
    goToFirstPage: () => setPage(0)
  }
}

export default useInvoiceList
