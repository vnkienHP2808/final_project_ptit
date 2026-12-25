import { useEffect, useState } from 'react'
import supplierService from '@/shared/services/supplier.service'
import type { SupplierDebtSummary } from '@/shared/types/supplier.type'
import { getErrorMessage } from '@/shared/utils/error.util'

const useSupplierDebtList = () => {
  const [debts, setDebts] = useState<SupplierDebtSummary[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [pageSize, setPageSize] = useState(10)
  const [search, setSearch] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCancelled = false
    setIsLoading(true)
    setLoadError(null)

    const timer = window.setTimeout(
      async () => {
        try {
          const response = await supplierService.getDebts(page, pageSize, search.trim() || undefined)
          if (isCancelled) return

          const result = response.data.data
          if (result.content.length === 0 && page > 0 && result.totalPages > 0) {
            setPage(result.totalPages - 1)
            return
          }
          setDebts(result.content)
          setTotal(result.totalElements)
        } catch (error) {
          if (!isCancelled) setLoadError(getErrorMessage(error))
        } finally {
          if (!isCancelled) setIsLoading(false)
        }
      },
      search ? 350 : 0
    )

    return () => {
      isCancelled = true
      window.clearTimeout(timer)
    }
  }, [page, pageSize, search, reloadKey])

  const reload = () => setReloadKey((key) => key + 1)

  const handleSearchChange = (value: string) => {
    setSearch(value)
    setPage(0)
  }

  const handlePageChange = (nextPage: number, nextSize: number) => {
    setPage(nextSize !== pageSize ? 0 : nextPage - 1)
    setPageSize(nextSize)
  }

  return {
    debts,
    total,
    page,
    pageSize,
    search,
    isLoading,
    loadError,
    reload,
    handleSearchChange,
    handlePageChange
  }
}

export default useSupplierDebtList
