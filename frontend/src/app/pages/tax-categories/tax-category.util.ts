import dayjs from 'dayjs'
import type { Tone } from '@/shared/design-system'
import type { TaxCategory } from '@/shared/types/tax-category.type'

// Trạng thái hiệu lực tính theo ngày (effectiveTo là ngày cuối còn hiệu lực, giống backend)
type TaxCategoryStatus = 'ACTIVE' | 'UPCOMING' | 'EXPIRED'

const getTaxCategoryStatus = (category: TaxCategory): TaxCategoryStatus => {
  const today = dayjs().startOf('day')
  const from = dayjs(category.effectiveFrom).startOf('day')
  if (from.isAfter(today)) return 'UPCOMING'

  const to = category.effectiveTo ? dayjs(category.effectiveTo).startOf('day') : null
  if (to && to.isBefore(today)) return 'EXPIRED'

  return 'ACTIVE'
}

const TAX_CATEGORY_STATUS_META: Record<TaxCategoryStatus, { label: string; tone: Tone }> = {
  ACTIVE: { label: 'Đang hiệu lực', tone: 'success' },
  UPCOMING: { label: 'Sắp hiệu lực', tone: 'info' },
  EXPIRED: { label: 'Đã hết hiệu lực', tone: 'neutral' }
}

const formatTaxRate = (rate: number) => {
  return new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 }).format(Number(rate))
}

// Ngày dạng yyyy-MM-dd đọc theo giờ máy (dayjs), tránh lệch một ngày như khi new Date() coi là giờ UTC
const formatTaxDate = (value?: string | null) => {
  return value ? dayjs(value).format('DD/MM/YYYY') : null
}

export { getTaxCategoryStatus, TAX_CATEGORY_STATUS_META, formatTaxRate, formatTaxDate }
export type { TaxCategoryStatus }
