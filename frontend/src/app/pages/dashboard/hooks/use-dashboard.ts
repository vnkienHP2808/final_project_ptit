import { useEffect, useMemo, useState } from 'react'
import dayjs, { type Dayjs } from 'dayjs'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import dashboardService from '@/shared/services/dashboard.service'
import type {
  DashboardPeriod,
  DashboardRangeParams,
  DebtSummary,
  InventorySummary,
  RevenueChart,
  RevenueSummary,
  StaffCost
} from '@/shared/types/dashboard.type'
import { getErrorMessage } from '@/shared/utils/error.util'

interface DashboardResource<T> {
  data: T | null
  isLoading: boolean
  error: string | null
}

type CustomRange = [Dayjs, Dayjs]

const createResource = <T>(): DashboardResource<T> => ({ data: null, isLoading: true, error: null })

const DATE_FORMAT = 'YYYY-MM-DD'

// Số ngày mặc định khi vừa chuyển sang "Tùy chọn khoảng ngày"
const DEFAULT_CUSTOM_DAYS = 30

const useDashboard = () => {
  const { showSuccess, showError } = useNotificationHook()
  const [period, setPeriod] = useState<DashboardPeriod>('THIS_MONTH')
  const [customRange, setCustomRange] = useState<CustomRange | null>(null)
  const [staffMonth, setStaffMonth] = useState<Dayjs>(dayjs())
  const [reloadKey, setReloadKey] = useState(0)
  const [isRefreshing, setIsRefreshing] = useState(false)

  const [revenue, setRevenue] = useState<DashboardResource<RevenueSummary>>(() => createResource<RevenueSummary>())
  const [inventory, setInventory] = useState<DashboardResource<InventorySummary>>(() =>
    createResource<InventorySummary>()
  )
  const [debts, setDebts] = useState<DashboardResource<DebtSummary>>(() => createResource<DebtSummary>())
  const [chart, setChart] = useState<DashboardResource<RevenueChart>>(() => createResource<RevenueChart>())
  const [staffCost, setStaffCost] = useState<DashboardResource<StaffCost>>(() => createResource<StaffCost>())

  const staffMonthStr = staffMonth.format('YYYY-MM')

  // Thẻ doanh thu và biểu đồ dùng chung một kỳ; null = đang chọn "Tùy chọn" nhưng chưa có khoảng ngày
  const rangeParams = useMemo<DashboardRangeParams | null>(() => {
    if (period !== 'CUSTOM') return { period }
    if (!customRange) return null
    return { period, from: customRange[0].format(DATE_FORMAT), to: customRange[1].format(DATE_FORMAT) }
  }, [period, customRange])

  const changePeriod = (next: DashboardPeriod) => {
    setPeriod(next)
    if (next === 'CUSTOM' && !customRange) {
      setCustomRange([dayjs().subtract(DEFAULT_CUSTOM_DAYS - 1, 'day'), dayjs()])
    }
  }

  useEffect(() => {
    if (!rangeParams) {
      setRevenue({ data: null, isLoading: false, error: null })
      return
    }
    let isCancelled = false
    setRevenue((current) => ({ ...current, isLoading: true, error: null }))

    dashboardService
      .getRevenue(rangeParams)
      .then((response) => {
        if (!isCancelled) setRevenue({ data: response.data.data, isLoading: false, error: null })
      })
      .catch((error: unknown) => {
        if (!isCancelled) setRevenue({ data: null, isLoading: false, error: getErrorMessage(error) })
      })

    return () => {
      isCancelled = true
    }
  }, [rangeParams, reloadKey])

  useEffect(() => {
    let isCancelled = false
    setInventory((current) => ({ ...current, isLoading: true, error: null }))

    dashboardService
      .getInventory()
      .then((response) => {
        if (!isCancelled) setInventory({ data: response.data.data, isLoading: false, error: null })
      })
      .catch((error: unknown) => {
        if (!isCancelled) setInventory({ data: null, isLoading: false, error: getErrorMessage(error) })
      })

    return () => {
      isCancelled = true
    }
  }, [reloadKey])

  useEffect(() => {
    let isCancelled = false
    setDebts((current) => ({ ...current, isLoading: true, error: null }))

    dashboardService
      .getDebts()
      .then((response) => {
        if (!isCancelled) setDebts({ data: response.data.data, isLoading: false, error: null })
      })
      .catch((error: unknown) => {
        if (!isCancelled) setDebts({ data: null, isLoading: false, error: getErrorMessage(error) })
      })

    return () => {
      isCancelled = true
    }
  }, [reloadKey])

  useEffect(() => {
    if (!rangeParams) {
      setChart({ data: null, isLoading: false, error: null })
      return
    }
    let isCancelled = false
    setChart((current) => ({ ...current, isLoading: true, error: null }))

    dashboardService
      .getRevenueChart(rangeParams)
      .then((response) => {
        if (!isCancelled) setChart({ data: response.data.data, isLoading: false, error: null })
      })
      .catch((error: unknown) => {
        if (!isCancelled) setChart({ data: null, isLoading: false, error: getErrorMessage(error) })
      })

    return () => {
      isCancelled = true
    }
  }, [rangeParams, reloadKey])

  useEffect(() => {
    let isCancelled = false
    setStaffCost((current) => ({ ...current, isLoading: true, error: null }))

    dashboardService
      .getStaffCost(staffMonthStr)
      .then((response) => {
        if (!isCancelled) setStaffCost({ data: response.data.data, isLoading: false, error: null })
      })
      .catch((error: unknown) => {
        if (!isCancelled) setStaffCost({ data: null, isLoading: false, error: getErrorMessage(error) })
      })

    return () => {
      isCancelled = true
    }
  }, [staffMonthStr, reloadKey])

  const reload = () => setReloadKey((key) => key + 1)

  // Xóa cache ở backend trước rồi mới tải lại toàn bộ số liệu
  const refresh = async () => {
    setIsRefreshing(true)
    try {
      const response = await dashboardService.refresh()
      showSuccess(response.data.message)
      reload()
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setIsRefreshing(false)
    }
  }

  return {
    period,
    changePeriod,
    customRange,
    setCustomRange,
    staffMonth,
    setStaffMonth,
    revenue,
    inventory,
    debts,
    chart,
    staffCost,
    isRefreshing,
    refresh,
    reload
  }
}

export type { CustomRange, DashboardResource }
export default useDashboard
