import { useEffect, useState } from 'react'
import taxCategoryService from '@/shared/services/tax-category.service'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { getTaxCategoryStatus } from '../tax-category.util'

interface SummaryState {
  active: number
  upcoming: number
  expired: number
}

const EMPTY_SUMMARY: SummaryState = { active: 0, upcoming: 0, expired: 0 }

const useTaxCategoryList = () => {
  const [categories, setCategories] = useState<TaxCategory[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [pageSize, setPageSize] = useState(10)
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  const [summary, setSummary] = useState<SummaryState>(EMPTY_SUMMARY)
  const [isSummaryLoading, setIsSummaryLoading] = useState(true)

  // Bảng dùng phân trang phía server; số liệu thống kê lấy một lần tối đa 50 mức thuế
  useEffect(() => {
    let isCancelled = false

    const fetchCategories = async () => {
      setIsLoading(true)
      setLoadError(null)
      try {
        const response = await taxCategoryService.getList(page, pageSize)
        if (isCancelled) return

        const result = response.data.data
        // Xóa hết bản ghi của trang cuối thì lùi về trang còn dữ liệu
        if (result.content.length === 0 && page > 0 && result.totalPages > 0) {
          setPage(result.totalPages - 1)
          return
        }
        setCategories(result.content)
        setTotal(result.totalElements)
      } catch (error) {
        if (!isCancelled) setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchCategories()
    return () => {
      isCancelled = true
    }
  }, [page, pageSize, reloadKey])

  useEffect(() => {
    let isCancelled = false

    const fetchSummary = async () => {
      setIsSummaryLoading(true)
      try {
        const response = await taxCategoryService.getList(0, 50)
        if (isCancelled) return
        const all = response.data.data.content
        setSummary({
          active: all.filter((item) => getTaxCategoryStatus(item) === 'ACTIVE').length,
          upcoming: all.filter((item) => getTaxCategoryStatus(item) === 'UPCOMING').length,
          expired: all.filter((item) => getTaxCategoryStatus(item) === 'EXPIRED').length
        })
      } catch {
        // Không chặn màn hình chính nếu riêng phần thống kê lỗi
        if (!isCancelled) setSummary(EMPTY_SUMMARY)
      } finally {
        if (!isCancelled) setIsSummaryLoading(false)
      }
    }

    void fetchSummary()
    return () => {
      isCancelled = true
    }
  }, [reloadKey])

  const reload = () => setReloadKey((key) => key + 1)

  const handlePageChange = (nextPage: number, nextSize: number) => {
    setPage(nextSize !== pageSize ? 0 : nextPage - 1)
    setPageSize(nextSize)
  }

  return {
    categories,
    total,
    page,
    pageSize,
    isLoading,
    loadError,
    summary,
    isSummaryLoading,
    reload,
    handlePageChange,
    goToFirstPage: () => setPage(0)
  }
}

export default useTaxCategoryList
export type { SummaryState }
