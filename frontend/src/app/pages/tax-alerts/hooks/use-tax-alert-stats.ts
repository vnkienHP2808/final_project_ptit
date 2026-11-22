import { useEffect, useState } from 'react'
import taxAlertService from '@/shared/services/tax-alert.service'
import type { TaxAlertSeverity } from '@/shared/types/tax-alert.type'
import { DEFAULT_STATUS, SEVERITY_ORDER } from '../tax-alert.constant'

/** null = không đếm được (lỗi riêng phần thống kê không chặn bảng) */
type TaxAlertStats = Record<TaxAlertSeverity, number | null>

const EMPTY: TaxAlertStats = { high: null, medium: null, low: null }

/** Số cảnh báo đang chờ xử lý theo mức độ: mỗi mức một lần gọi size=1, chỉ lấy total */
const useTaxAlertStats = (reloadKey: number) => {
  const [stats, setStats] = useState<TaxAlertStats>(EMPTY)
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    setIsLoading(true)
    Promise.all(
      SEVERITY_ORDER.map((severity) => taxAlertService.count({ status: DEFAULT_STATUS, severity }).catch(() => null))
    )
      .then((counts) => {
        if (cancelled) return
        setStats(Object.fromEntries(SEVERITY_ORDER.map((s, i) => [s, counts[i]])) as TaxAlertStats)
      })
      .finally(() => !cancelled && setIsLoading(false))
    return () => {
      cancelled = true
    }
  }, [reloadKey])

  return { stats, isLoading }
}

export default useTaxAlertStats
export type { TaxAlertStats }
