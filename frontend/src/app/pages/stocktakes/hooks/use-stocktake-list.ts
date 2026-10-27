import { useEffect, useState } from 'react'
import stocktakeService from '@/shared/services/stocktake.service'
import type { StocktakeListFilters, StocktakeSummary } from '@/shared/types/stocktake.type'
import { getErrorMessage } from '@/shared/utils/error.util'

const useStocktakeList = () => {
  const [stocktakes, setStocktakes] = useState<StocktakeSummary[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [pageSize, setPageSize] = useState(10)
  const [filters, setFilters] = useState<StocktakeListFilters>({})
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCancelled = false
    setIsLoading(true)
    setLoadError(null)

    const fetchStocktakes = async () => {
      try {
        const response = await stocktakeService.getList(page, pageSize, filters)
        if (isCancelled) return

        const result = response.data.data
        if (result.content.length === 0 && page > 0 && result.totalPages > 0) {
          setPage(result.totalPages - 1)
          return
        }
        setStocktakes(result.content)
        setTotal(result.totalElements)
      } catch (error) {
        if (!isCancelled) setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchStocktakes()
    return () => {
      isCancelled = true
    }
  }, [page, pageSize, filters, reloadKey])

  const reload = () => setReloadKey((key) => key + 1)

  const updateFilters = (patch: Partial<StocktakeListFilters>) => {
    setFilters((current) => {
      const next: StocktakeListFilters = { ...current, ...patch }
      ;(Object.keys(next) as (keyof StocktakeListFilters)[]).forEach((key) => {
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
    stocktakes,
    total,
    page,
    pageSize,
    filters,
    isLoading,
    loadError,
    reload,
    updateFilters,
    resetFilters,
    handlePageChange,
    goToFirstPage: () => setPage(0)
  }
}

export default useStocktakeList
