import { useEffect, useState } from 'react'
import salaryRuleService from '@/shared/services/salary-rule.service'
import type { SalaryRule, SalaryRuleType } from '@/shared/types/salary-rule.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { getSalaryRuleStatus } from '../salary-rule.util'

const PAGE_SIZE = 10

const createEmptyCounts = (): Record<SalaryRuleType, number> => ({
  MINIMUM_WAGE: 0,
  INSURANCE: 0,
  TAX: 0,
  OVERTIME: 0,
  WORK: 0
})

const useSalaryRuleList = () => {
  const [rules, setRules] = useState<SalaryRule[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  const [searchText, setSearchText] = useState('')
  const [selectedType, setSelectedType] = useState<SalaryRuleType | null>(null)
  const [onlyActive, setOnlyActive] = useState(false)
  const [page, setPage] = useState(1)

  useEffect(() => {
    let isCancelled = false

    const fetchRules = async () => {
      setIsLoading(true)
      setLoadError(null)
      try {
        const response = await salaryRuleService.getList()
        if (!isCancelled) setRules(response.data.data)
      } catch (error) {
        if (!isCancelled) setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchRules()
    return () => {
      isCancelled = true
    }
  }, [reloadKey])

  const searchKeyword = searchText.trim().toLowerCase()
  const searchedRules = rules.filter((rule) => {
    if (!searchKeyword) return true
    return (
      rule.label.toLowerCase().includes(searchKeyword) ||
      rule.ruleKey.toLowerCase().includes(searchKeyword) ||
      (rule.description ?? '').toLowerCase().includes(searchKeyword)
    )
  })

  const counts = createEmptyCounts()
  searchedRules.forEach((rule) => {
    counts[rule.ruleType] += 1
  })

  const filteredRules = searchedRules.filter((rule) => {
    if (selectedType && rule.ruleType !== selectedType) return false
    if (onlyActive && getSalaryRuleStatus(rule) !== 'ACTIVE') return false
    return true
  })

  const totalPages = Math.max(1, Math.ceil(filteredRules.length / PAGE_SIZE))
  const pagedRules = filteredRules.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)

  const activeCount = rules.filter((rule) => getSalaryRuleStatus(rule) === 'ACTIVE').length
  const upcomingCount = rules.filter((rule) => getSalaryRuleStatus(rule) === 'UPCOMING').length
  const expiredCount = rules.filter((rule) => getSalaryRuleStatus(rule) === 'EXPIRED').length

  // Đổi bộ lọc thì quay về trang đầu; xóa bớt dữ liệu thì không giữ trang vượt quá số trang thực tế
  useEffect(() => {
    setPage(1)
  }, [searchText, selectedType, onlyActive])

  useEffect(() => {
    if (page > totalPages) setPage(totalPages)
  }, [page, totalPages])

  const reload = () => setReloadKey((key) => key + 1)

  const resetFilters = () => {
    setSearchText('')
    setSelectedType(null)
    setOnlyActive(false)
    setPage(1)
  }

  return {
    rules,
    pagedRules,
    counts,
    searchedTotal: searchedRules.length,
    filteredTotal: filteredRules.length,
    activeCount,
    upcomingCount,
    expiredCount,
    isLoading,
    loadError,
    page,
    pageSize: PAGE_SIZE,
    searchText,
    selectedType,
    onlyActive,
    setSearchText,
    setSelectedType,
    setOnlyActive,
    setPage,
    reload,
    resetFilters
  }
}

export default useSalaryRuleList
