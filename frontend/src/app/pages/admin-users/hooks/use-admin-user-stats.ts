import { useEffect, useState } from 'react'
import adminUserService from '@/shared/services/admin-user.service'

interface AdminUserStatsData {
  total: number
  active: number
  locked: number
  inactive: number
}

const EMPTY_STATS: AdminUserStatsData = { total: 0, active: 0, locked: 0, inactive: 0 }

const useAdminUserStats = (reloadKey: number) => {
  const [stats, setStats] = useState<AdminUserStatsData>(EMPTY_STATS)
  const [isStatsLoading, setIsStatsLoading] = useState(true)

  // Ba truy vấn size=1 chỉ lấy totalElements để thống kê toàn hệ thống, không phụ thuộc bộ lọc
  useEffect(() => {
    let isCancelled = false

    const fetchStats = async () => {
      setIsStatsLoading(true)
      try {
        const [allResponse, activeResponse, lockedResponse, inactiveResponse] = await Promise.all([
          adminUserService.getList({ page: 0, size: 1, includeInactive: true }),
          adminUserService.getList({ page: 0, size: 1, status: 'ACTIVE', includeInactive: true }),
          adminUserService.getList({ page: 0, size: 1, status: 'LOCKED', includeInactive: true }),
          adminUserService.getList({ page: 0, size: 1, status: 'INACTIVE', includeInactive: true })
        ])
        if (isCancelled) return

        setStats({
          total: allResponse.data.data.totalElements,
          active: activeResponse.data.data.totalElements,
          locked: lockedResponse.data.data.totalElements,
          inactive: inactiveResponse.data.data.totalElements
        })
      } catch {
        if (!isCancelled) setStats(EMPTY_STATS)
      } finally {
        if (!isCancelled) setIsStatsLoading(false)
      }
    }

    void fetchStats()
    return () => {
      isCancelled = true
    }
  }, [reloadKey])

  return { stats, isStatsLoading }
}

export default useAdminUserStats
export type { AdminUserStatsData }
