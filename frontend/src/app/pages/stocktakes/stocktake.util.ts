import dayjs from 'dayjs'
import type { StocktakeStatus } from '@/shared/types/stocktake.type'

const STOCKTAKE_STATUS_META: Record<StocktakeStatus, { label: string; color: string }> = {
  DRAFT: { label: 'Nháp', color: 'default' },
  PENDING_APPROVAL: { label: 'Chờ duyệt', color: 'gold' },
  APPROVED: { label: 'Đã duyệt', color: 'green' },
  REJECTED: { label: 'Bị từ chối', color: 'red' }
}

const STOCKTAKE_STATUS_OPTIONS: { value: StocktakeStatus; label: string }[] = (
  Object.keys(STOCKTAKE_STATUS_META) as StocktakeStatus[]
).map((status) => ({ value: status, label: STOCKTAKE_STATUS_META[status].label }))

const formatStocktakeDate = (value: string) => dayjs(value).format('DD/MM/YYYY')

const formatStocktakeQuantity = (value: number | null | undefined) => {
  if (value === null || value === undefined) return '—'
  return Number(value).toLocaleString('vi-VN', { maximumFractionDigits: 3 })
}

const getDifferenceTone = (value: number | null | undefined) => {
  if (value === null || value === undefined || Number(value) === 0) return 'text-slate-400'
  return Number(value) > 0 ? 'text-emerald-600' : 'text-rose-600'
}

const isEditableStatus = (status: StocktakeStatus) => status === 'DRAFT' || status === 'REJECTED'

export {
  STOCKTAKE_STATUS_META,
  STOCKTAKE_STATUS_OPTIONS,
  formatStocktakeDate,
  formatStocktakeQuantity,
  getDifferenceTone,
  isEditableStatus
}
