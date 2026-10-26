import { useEffect, useState } from 'react'
import adminUserService from '@/shared/services/admin-user.service'
import type { AdminUser, UserStatus } from '@/shared/types/admin-user.type'
import type { RoleCode } from '@/shared/types/auth.type'
import { getErrorMessage } from '@/shared/utils/error.util'

const DEFAULT_PAGE_SIZE = 10

const useAdminUserList = () => {
  const [users, setUsers] = useState<AdminUser[]>([])
  const [total, setTotal] = useState(0)
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(DEFAULT_PAGE_SIZE)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState<UserStatus | undefined>()
  const [role, setRole] = useState<RoleCode | undefined>()
  const [showInactive, setShowInactive] = useState(false)

  // Gõ tìm kiếm chờ 400ms để tránh gọi API ở mỗi ký tự
  useEffect(() => {
    const keyword = searchInput.trim()
    if (keyword === search) return

    const timer = window.setTimeout(() => {
      setSearch(keyword)
      setPage(1)
    }, 400)

    return () => window.clearTimeout(timer)
  }, [searchInput, search])

  useEffect(() => {
    let isCancelled = false

    const fetchUsers = async () => {
      setIsLoading(true)
      setLoadError(null)
      try {
        const response = await adminUserService.getList({
          page: page - 1,
          size: pageSize,
          search: search || undefined,
          status,
          role,
          includeInactive: showInactive || status === 'INACTIVE'
        })
        if (isCancelled) return

        setUsers(response.data.data.content)
        setTotal(response.data.data.totalElements)
      } catch (error) {
        if (isCancelled) return
        setUsers([])
        setTotal(0)
        setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchUsers()
    return () => {
      isCancelled = true
    }
  }, [page, pageSize, search, status, role, showInactive, reloadKey])

  // Xóa bớt dữ liệu có thể làm trang hiện tại vượt quá tổng số trang
  useEffect(() => {
    const totalPages = Math.max(1, Math.ceil(total / pageSize))
    if (page > totalPages) setPage(totalPages)
  }, [page, pageSize, total])

  const reload = () => setReloadKey((key) => key + 1)

  const resetFilters = () => {
    setSearchInput('')
    setSearch('')
    setStatus(undefined)
    setRole(undefined)
    setShowInactive(false)
    setPage(1)
  }

  const handleSearchChange = (value: string) => {
    setSearchInput(value)
    if (!value) {
      setSearch('')
      setPage(1)
    }
  }

  const handleStatusChange = (value?: UserStatus) => {
    setStatus(value)
    setShowInactive(value === 'INACTIVE')
    setPage(1)
  }

  // Hiển thị cả tài khoản đã vô hiệu hoá khi bấm vào thẻ "Tổng tài khoản"
  const showAllUsers = () => {
    setStatus(undefined)
    setShowInactive(true)
    setPage(1)
  }

  const handleRoleChange = (value?: RoleCode) => {
    setRole(value)
    setPage(1)
  }

  const handlePageChange = (nextPage: number, nextPageSize: number) => {
    if (nextPageSize !== pageSize) {
      setPageSize(nextPageSize)
      setPage(1)
      return
    }
    setPage(nextPage)
  }

  return {
    users,
    total,
    isLoading,
    loadError,
    reloadKey,
    page,
    pageSize,
    searchInput,
    search,
    status,
    role,
    showInactive,
    hasFilters: Boolean(search || status || role || showInactive),
    reload,
    resetFilters,
    showAllUsers,
    handleSearchChange,
    handleStatusChange,
    handleRoleChange,
    handlePageChange
  }
}

export default useAdminUserList
export { DEFAULT_PAGE_SIZE }
