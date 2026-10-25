import type { Dayjs } from 'dayjs'
import type { CreateTaxCategoryRequest, TaxCategory } from '@/shared/types/tax-category.type'

interface TaxCategoryFormValues {
  name: string
  rate: number | null
  effectiveFrom: Dayjs
  effectiveTo: Dayjs | null
  description: string
}

interface TaxCategoryFormModalProps {
  open: boolean
  category: TaxCategory | null
  onCancel: () => void
  onSubmit: (payload: CreateTaxCategoryRequest, id?: number) => Promise<boolean>
}

export type { TaxCategoryFormValues, TaxCategoryFormModalProps }
