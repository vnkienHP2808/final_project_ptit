import { useEffect, useMemo, useState } from 'react'
import { useToast } from '@/shared/design-system'
import employeeService from '@/shared/services/employee.service'
import type { ContractType, Employee, EmployeeListParams } from '@/shared/types/employee.type'
import type { SpringPage } from '@/shared/types/http.type'

// Danh sách nhân viên: tải, tìm kiếm (nhấn Enter), lọc loại hợp đồng, phân trang. Logic giữ nguyên bản cũ.
const useEmployeeList = () => {
  const toast = useToast()
  const [data, setData] = useState<Employee[]>([])
  const [loading, setLoading] = useState(false)
  // Trang đếm từ 0 như API
  const [page, setPage] = useState(0)
  const [pageSize, setPageSize] = useState(10)
  const [total, setTotal] = useState(0)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [contractType, setContractType] = useState<ContractType | undefined>(undefined)

  const load = async (params: Partial<EmployeeListParams> = {}) => {
    setLoading(true)
    try {
      const response = await employeeService.getList({
        page,
        size: pageSize,
        search: search || undefined,
        contractType,
        ...params
      })
      const springPage = response.data.data as SpringPage<Employee>
      setData(springPage.content)
      setTotal(springPage.totalElements)
    } catch {
      toast.danger('Không tải được danh sách nhân viên')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, pageSize, search, contractType])

  const stats = useMemo(() => {
    const working = data.filter((item) => !item.endDate).length
    const probation = data.filter((item) => item.contractType === 'PROBATION').length
    const departments = new Set(data.map((item) => item.department).filter(Boolean)).size
    return { working, probation, departments }
  }, [data])

  const handleSearch = (value: string) => {
    setSearch(value.trim())
    setPage(0)
  }

  const handleContractTypeChange = (value?: ContractType) => {
    setContractType(value)
    setPage(0)
  }

  const resetFilters = () => {
    setSearchInput('')
    setSearch('')
    setContractType(undefined)
    setPage(0)
  }

  /** Trang đếm từ 1 như Pagination */
  const handlePageChange = (nextPage: number, nextSize: number) => {
    setPage(nextPage - 1)
    setPageSize(nextSize)
  }

  /** Sau khi xóa: xóa dòng cuối của trang sau thì lùi một trang, ngược lại tải lại */
  const handleDeleted = () => {
    if (data.length === 1 && page > 0) setPage(page - 1)
    else load()
  }

  return {
    data,
    loading,
    page,
    pageSize,
    total,
    searchInput,
    search,
    contractType,
    stats,
    setSearchInput,
    reload: () => load(),
    handleSearch,
    handleContractTypeChange,
    resetFilters,
    handlePageChange,
    handleDeleted
  }
}

export default useEmployeeList
