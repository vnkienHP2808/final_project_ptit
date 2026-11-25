import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import taxAlertService from '@/shared/services/tax-alert.service'
import type { TaxAlert, TaxAlertSeverity, TaxAlertStatus } from '@/shared/types/tax-alert.type'
import { DEFAULT_STATUS, PAGE_SIZE, SEVERITY_META, STATUS_META } from '../tax-alert.constant'
import { taxAlertErrorMessage } from '../tax-alert.util'

interface TaxAlertFilters {
  status: TaxAlertStatus
  severity?: TaxAlertSeverity
}

const isStatus = (value: string | null): value is TaxAlertStatus => !!value && value in STATUS_META
const isSeverity = (value: string | null): value is TaxAlertSeverity => !!value && value in SEVERITY_META

/**
 * Danh sách cảnh báo, bộ lọc nằm trên URL (?status=&severity=&page=) để chia sẻ link và nút Back giữ đúng chỗ.
 * Không có status trên URL nghĩa là "Chờ xử lý" (giống mặc định của AI).
 */
const useTaxAlertList = () => {
  const [params, setParams] = useSearchParams()
  const statusParam = params.get('status')
  const severityParam = params.get('severity')
  const filters: TaxAlertFilters = {
    status: isStatus(statusParam) ? statusParam : DEFAULT_STATUS,
    severity: isSeverity(severityParam) ? severityParam : undefined
  }
  const page = Math.max(1, Number(params.get('page')) || 1)
  const [pageSize, setPageSize] = useState(PAGE_SIZE)
  const [items, setItems] = useState<TaxAlert[]>([])
  const [total, setTotal] = useState(0)
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  /** Đổi vài tham số URL, giữ các tham số khác; đổi bộ lọc thì về trang 1 */
  const update = useCallback(
    (changes: Record<string, string | undefined>, keepPage = false) => {
      setParams(
        (prev) => {
          const next = new URLSearchParams(prev)
          for (const [key, value] of Object.entries(changes)) {
            if (value) next.set(key, value)
            else next.delete(key)
          }
          if (!keepPage) next.delete('page')
          return next
        },
        { replace: true }
      )
    },
    [setParams]
  )

  const { status, severity } = filters
  useEffect(() => {
    let cancelled = false
    setIsLoading(true)
    taxAlertService
      .list({ status, severity, page, size: pageSize })
      .then(({ data }) => {
        if (cancelled) return
        // Xử lý hết cảnh báo của trang cuối thì lùi về trang còn dữ liệu
        if (data.items.length === 0 && page > 1 && data.total > 0) {
          update({ page: String(Math.ceil(data.total / pageSize)) }, true)
          return
        }
        setItems(data.items)
        setTotal(data.total)
        setLoadError(null)
      })
      .catch((error) => !cancelled && setLoadError(taxAlertErrorMessage(error)))
      .finally(() => !cancelled && setIsLoading(false))
    return () => {
      cancelled = true
    }
  }, [status, severity, page, pageSize, reloadKey, update])

  return {
    items,
    total,
    page,
    pageSize,
    isLoading,
    loadError,
    reloadKey,
    filters,
    hasFilters: filters.status !== DEFAULT_STATUS || Boolean(filters.severity),
    reload: useCallback(() => setReloadKey((key) => key + 1), []),
    setStatus: (value: TaxAlertStatus) => update({ status: value === DEFAULT_STATUS ? undefined : value }),
    setSeverity: (value?: TaxAlertSeverity) => update({ severity: value }),
    /** Thẻ đếm: xem cảnh báo chờ xử lý của một mức độ (một lần ghi URL cho cả hai tham số) */
    showOpen: (value?: TaxAlertSeverity) => update({ status: undefined, severity: value }),
    resetFilters: () => update({ status: undefined, severity: undefined }),
    handlePageChange: (nextPage: number, nextSize: number) => {
      setPageSize(nextSize)
      update({ page: nextPage > 1 ? String(nextPage) : undefined }, true)
    }
  }
}

export default useTaxAlertList
export type { TaxAlertFilters }
