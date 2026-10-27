import { useEffect, useState } from 'react'
import categoryService from '@/shared/services/category.service'
import type { Category } from '@/shared/types/category.type'
import { getErrorMessage } from '@/shared/utils/error.util'

// Bảng nhóm hàng trong tab "Nhóm hàng": phân trang và tìm kiếm phía server
const useCategoryList = () => {
  const [categories, setCategories] = useState<Category[]>([])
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

    // Đợi người dùng ngừng gõ 350ms để tránh gọi API liên tục
    const timer = window.setTimeout(
      async () => {
        try {
          const response = await categoryService.getList(page, pageSize, search.trim() || undefined)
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
    categories,
    total,
    page,
    pageSize,
    search,
    isLoading,
    loadError,
    reload,
    handleSearchChange,
    handlePageChange,
    goToFirstPage: () => setPage(0)
  }
}

export default useCategoryList
