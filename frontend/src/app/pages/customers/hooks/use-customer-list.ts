import { useEffect, useState } from 'react'
import customerService from '@/shared/services/customer.service'
import type { Customer, CustomerGroup } from '@/shared/types/customer.type'
import { getErrorMessage } from '@/shared/utils/error.util'

const useCustomerList = () => {
  const [customers, setCustomers] = useState<Customer[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [pageSize, setPageSize] = useState(10)
  const [search, setSearch] = useState('')
  const [group, setGroup] = useState<CustomerGroup | undefined>(undefined)
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  // Tìm kiếm phía server, chờ người dùng ngừng gõ 350ms để tránh gọi API liên tục
  useEffect(() => {
    let isCancelled = false
    setIsLoading(true)
    setLoadError(null)

    const timer = window.setTimeout(
      async () => {
        try {
          const response = await customerService.getList(page, pageSize, search.trim() || undefined, group)
          if (isCancelled) return

          const result = response.data.data
          // Trang cuối bị xóa hết bản ghi thì lùi về trang còn dữ liệu
          if (result.content.length === 0 && page > 0 && result.totalPages > 0) {
            setPage(result.totalPages - 1)
            return
          }
          setCustomers(result.content)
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
  }, [page, pageSize, search, group, reloadKey])

  const reload = () => setReloadKey((key) => key + 1)

  const handleSearchChange = (value: string) => {
    setSearch(value)
    setPage(0)
  }

  const handleGroupChange = (value?: CustomerGroup) => {
    setGroup(value)
    setPage(0)
  }

  const handlePageChange = (nextPage: number, nextSize: number) => {
    setPage(nextSize !== pageSize ? 0 : nextPage - 1)
    setPageSize(nextSize)
  }

  // Xóa toàn bộ bộ lọc để quay về danh sách khách hàng ban đầu
  const handleResetFilters = () => {
    setSearch('')
    setGroup(undefined)
    setPage(0)
  }

  return {
    customers,
    total,
    page,
    pageSize,
    search,
    group,
    isLoading,
    loadError,
    reload,
    handleSearchChange,
    handleGroupChange,
    handleResetFilters,
    handlePageChange,
    goToFirstPage: () => setPage(0)
  }
}

export default useCustomerList
