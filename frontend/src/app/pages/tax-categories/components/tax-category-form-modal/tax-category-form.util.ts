import dayjs from 'dayjs'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import type { TaxCategoryFormValues } from './tax-category-form.type'

const RATE_PRESETS = [0, 5, 8, 10]

const toFormValues = (category: TaxCategory | null): TaxCategoryFormValues => ({
  name: category?.name ?? '',
  rate: category ? Number(category.rate) : null,
  effectiveFrom: category ? dayjs(category.effectiveFrom) : dayjs(),
  effectiveTo: category?.effectiveTo ? dayjs(category.effectiveTo) : null,
  description: category?.description ?? ''
})

export { RATE_PRESETS, toFormValues }
