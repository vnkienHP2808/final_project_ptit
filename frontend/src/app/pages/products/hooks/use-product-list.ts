import { useEffect, useState } from 'react'
import useRememberedState from '@/shared/hook/useRememberedState'
import productService from '@/shared/services/product.service'
import type { ProductSummary } from '@/shared/types/product.type'
import { getErrorMessage } from '@/shared/utils/error.util'

const useProductList = () => {
  const [products, setProducts] = useState<ProductSummary[]>([])
  const [total, setTotal] = useState(0)
  // Trang, số dòng và bộ lọc được nhớ trong phiên: mở trang chi tiết rồi quay lại vẫn đúng chỗ cũ
  const [page, setPage] = useRememberedState('products.page', 0)
  const [pageSize, setPageSize] = useRememberedState('products.pageSize', 10)
  const [search, setSearch] = useRememberedState('products.search', '')
  const [categoryId, setCategoryId] = useRememberedState<number | undefined>('products.categoryId', undefined)
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCancelled = false
    setIsLoading(true)
    setLoadError(null)

    // Tìm kiếm phía server, đợi người dùng ngừng gõ 350ms để tránh gọi API liên tục
    const timer = window.setTimeout(
      async () => {
        try {
          const response = await productService.getList(page, pageSize, search.trim() || undefined, categoryId)
          if (isCancelled) return

          const result = response.data.data
          if (result.content.length === 0 && page > 0 && result.totalPages > 0) {
            setPage(result.totalPages - 1)
            return
          }
          setProducts(result.content)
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
  }, [page, pageSize, search, categoryId, reloadKey, setPage])

  const reload = () => setReloadKey((key) => key + 1)

  const handleSearchChange = (value: string) => {
    setSearch(value)
    setPage(0)
  }

  const handleCategoryChange = (value?: number) => {
    setCategoryId(value)
    setPage(0)
  }

  const handlePageChange = (nextPage: number, nextSize: number) => {
    setPage(nextSize !== pageSize ? 0 : nextPage - 1)
    setPageSize(nextSize)
  }

  const handleResetFilters = () => {
    setSearch('')
    setCategoryId(undefined)
    setPage(0)
  }

  return {
    products,
    total,
    page,
    pageSize,
    search,
    categoryId,
    isLoading,
    loadError,
    reload,
    handleSearchChange,
    handleCategoryChange,
    handleResetFilters,
    handlePageChange,
    goToFirstPage: () => setPage(0)
  }
}

export default useProductList
