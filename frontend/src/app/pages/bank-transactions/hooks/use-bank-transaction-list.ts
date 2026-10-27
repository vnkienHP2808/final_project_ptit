import { useEffect, useState } from 'react'
import bankTransactionService from '@/shared/services/bank-transaction.service'
import type { BankTransactionListFilters, BankTransactionSummary } from '@/shared/types/bank-transaction.type'
import { getErrorMessage } from '@/shared/utils/error.util'

const useBankTransactionList = () => {
  const [transactions, setTransactions] = useState<BankTransactionSummary[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [pageSize, setPageSize] = useState(10)
  const [filters, setFilters] = useState<BankTransactionListFilters>({})
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCancelled = false
    setIsLoading(true)
    setLoadError(null)

    const fetchTransactions = async () => {
      try {
        const response = await bankTransactionService.getList(page, pageSize, filters)
        if (isCancelled) return

        const result = response.data.data
        if (result.content.length === 0 && page > 0 && result.totalPages > 0) {
          setPage(result.totalPages - 1)
          return
        }
        setTransactions(result.content)
        setTotal(result.totalElements)
      } catch (error) {
        if (!isCancelled) setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchTransactions()
    return () => {
      isCancelled = true
    }
  }, [page, pageSize, filters, reloadKey])

  const reload = () => setReloadKey((key) => key + 1)

  // Cập nhật từng phần bộ lọc, bỏ hẳn key khi người dùng xóa điều kiện
  const updateFilters = (patch: Partial<BankTransactionListFilters>) => {
    setFilters((current) => {
      const next = { ...current, ...patch }
      if (!next.status) delete next.status
      if (!next.date) delete next.date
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
    transactions,
    total,
    page,
    pageSize,
    filters,
    isLoading,
    loadError,
    reload,
    updateFilters,
    resetFilters,
    handlePageChange
  }
}

export default useBankTransactionList
