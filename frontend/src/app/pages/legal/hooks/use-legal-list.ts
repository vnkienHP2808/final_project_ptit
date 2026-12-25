import { useCallback, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import legalService from '@/shared/services/legal.service'
import type { LegalDocumentSummary, LegalStatusFilter } from '@/shared/types/legal.type'
import { PAGE_SIZE } from '../legal.constant'
import { legalErrorMessage } from '../legal.util'

const SEARCH_DEBOUNCE_MS = 300

export interface LegalFilters {
  q: string
  taxType?: string
  documentType?: string
  status?: LegalStatusFilter
}

/**
 * Danh sách văn bản, bộ lọc nằm trên URL (?q=&tax=&type=&status=&page=) để chia sẻ link và nút Back giữ đúng chỗ.
 * Ô tìm kiếm gõ tới đâu hiện tới đó, nhưng chỉ ghi lên URL và gọi API sau 300 ms ngừng gõ.
 */
const useLegalList = () => {
  const [params, setParams] = useSearchParams()
  const filters: LegalFilters = {
    q: params.get('q') ?? '',
    taxType: params.get('tax') || undefined,
    documentType: params.get('type') || undefined,
    status: (params.get('status') || undefined) as LegalStatusFilter | undefined
  }
  const page = Math.max(1, Number(params.get('page')) || 1)
  const [pageSize, setPageSize] = useState(PAGE_SIZE)
  const [searchInput, setSearchInput] = useState(filters.q)
  const [items, setItems] = useState<LegalDocumentSummary[]>([])
  const [total, setTotal] = useState(0)
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)

  /** Đổi vài tham số URL, giữ các tham số khác (doc, chunk của bảng chi tiết); đổi bộ lọc thì về trang 1 */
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

  const { q, taxType, documentType, status } = filters
  useEffect(() => {
    let cancelled = false
    setIsLoading(true)
    legalService
      .list({ q: q.trim() || undefined, tax_type: taxType, document_type: documentType, status, page, size: pageSize })
      .then(({ data }) => {
        if (cancelled) return
        setItems(data.items)
        setTotal(data.total)
        setLoadError(null)
      })
      .catch((error) => !cancelled && setLoadError(legalErrorMessage(error)))
      .finally(() => !cancelled && setIsLoading(false))
    return () => {
      cancelled = true
    }
  }, [q, taxType, documentType, status, page, pageSize, reloadKey])

  // URL đổi từ ngoài (Back, link chia sẻ, bấm "Xóa lọc") thì ô tìm hiện đúng từ khóa
  useEffect(() => setSearchInput(q), [q])
  useEffect(() => () => clearTimeout(timer.current), [])

  const handleSearchChange = (value: string) => {
    setSearchInput(value)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => update({ q: value.trim() || undefined }), SEARCH_DEBOUNCE_MS)
  }

  return {
    items,
    total,
    page,
    pageSize,
    isLoading,
    loadError,
    reloadKey,
    filters,
    searchInput,
    hasFilters: Boolean(q.trim() || taxType || documentType || status),
    reload: () => setReloadKey((k) => k + 1),
    handleSearchChange,
    setStatus: (value?: LegalStatusFilter) => update({ status: value }),
    setTaxType: (value?: string) => update({ tax: value }),
    setDocumentType: (value?: string) => update({ type: value }),
    resetFilters: () => {
      clearTimeout(timer.current)
      setSearchInput('')
      update({ q: undefined, tax: undefined, type: undefined, status: undefined })
    },
    handlePageChange: (nextPage: number, nextSize: number) => {
      setPageSize(nextSize)
      update({ page: nextPage > 1 ? String(nextPage) : undefined }, true)
    }
  }
}

export default useLegalList
