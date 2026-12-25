import type { Dayjs } from 'dayjs'
import type { CreateTaxCategoryRequest, TaxCategory } from '@/shared/types/tax-category.type'

interface TaxCategoryFormValues {
  name: string
  rate: number | null
  // Ô ngày của design system cho null khi trống hoặc gõ sai, luật kiểm tra sẽ chặn trước khi gửi
  effectiveFrom: Dayjs | null
  effectiveTo: Dayjs | null
  description: string
}

/** Ô số và ô ngày cho null cả khi trống lẫn khi gõ sai, nên câu lỗi của chữ gõ sai được giữ riêng */
type TaxCategoryInputField = 'rate' | 'effectiveFrom' | 'effectiveTo'

interface TaxCategoryInputErrorProps {
  /** Câu lỗi của chữ gõ sai trong ô (null nếu hợp lệ hoặc trống), dùng trong luật kiểm tra để chặn lưu */
  getInputError: (name: TaxCategoryInputField) => string | null
  onInputInvalid: (name: TaxCategoryInputField, message: string | null) => void
}

interface TaxCategoryFormModalProps {
  open: boolean
  category: TaxCategory | null
  onCancel: () => void
  onSubmit: (payload: CreateTaxCategoryRequest, id?: number) => Promise<boolean>
}

export type { TaxCategoryFormValues, TaxCategoryFormModalProps, TaxCategoryInputField, TaxCategoryInputErrorProps }
