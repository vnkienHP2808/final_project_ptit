import { useEffect, useState } from 'react'
import dayjs, { type Dayjs } from 'dayjs'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import dashboardService from '@/shared/services/dashboard.service'
import type {
  DashboardPeriod,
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

const createResource = <T>(): DashboardResource<T> => ({ data: null, isLoading: true, error: null })

const useDashboard = () => {
  const { showSuccess, showError } = useNotificationHook()
  const [period, setPeriod] = useState<DashboardPeriod>('THIS_MONTH')
  const [chartDays, setChartDays] = useState(7)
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

  useEffect(() => {
    let isCancelled = false
    setRevenue((current) => ({ ...current, isLoading: true, error: null }))

    dashboardService
      .getRevenue(period)
      .then((response) => {
        if (!isCancelled) setRevenue({ data: response.data.data, isLoading: false, error: null })
      })
      .catch((error: unknown) => {
        if (!isCancelled) setRevenue({ data: null, isLoading: false, error: getErrorMessage(error) })
      })

    return () => {
      isCancelled = true
    }
  }, [period, reloadKey])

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
    let isCancelled = false
    setChart((current) => ({ ...current, isLoading: true, error: null }))

    dashboardService
      .getRevenueChart(chartDays)
      .then((response) => {
        if (!isCancelled) setChart({ data: response.data.data, isLoading: false, error: null })
      })
      .catch((error: unknown) => {
        if (!isCancelled) setChart({ data: null, isLoading: false, error: getErrorMessage(error) })
      })

    return () => {
      isCancelled = true
    }
  }, [chartDays, reloadKey])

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
    setPeriod,
    chartDays,
    setChartDays,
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

export type { DashboardResource }
export default useDashboard
