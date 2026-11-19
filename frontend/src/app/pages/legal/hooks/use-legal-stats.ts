import { useEffect, useState } from 'react'
import legalService from '@/shared/services/legal.service'
import type { LegalStatusFilter } from '@/shared/types/legal.type'

const STAT_STATUSES = ['active', 'awaiting_review', 'superseded', 'expired'] as const satisfies LegalStatusFilter[]
type StatStatus = (typeof STAT_STATUSES)[number]
type LegalStats = Record<StatStatus, number | null>

const EMPTY: LegalStats = { active: null, awaiting_review: null, superseded: null, expired: null }

/** Số văn bản theo 4 trạng thái của thẻ đếm (mỗi thẻ một lần gọi size=1); thẻ lỗi hiện "—" */
const useLegalStats = (reloadKey: number) => {
  const [stats, setStats] = useState<LegalStats>(EMPTY)
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    setIsLoading(true)
    Promise.all(STAT_STATUSES.map((s) => legalService.count(s).catch(() => null))).then((counts) => {
      if (cancelled) return
      setStats(Object.fromEntries(STAT_STATUSES.map((s, i) => [s, counts[i]])) as LegalStats)
      setIsLoading(false)
    })
    return () => {
      cancelled = true
    }
  }, [reloadKey])

  return { stats, isLoading }
}

export default useLegalStats
export type { LegalStats, StatStatus }
