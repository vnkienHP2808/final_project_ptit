// Khớp với TaxCategoryResponse của backend (GET/POST/PUT /api/tax-categories)
interface TaxCategory {
  id: number
  name: string
  rate: number
  effectiveFrom: string // yyyy-MM-dd
  effectiveTo: string | null // null = không giới hạn
  description: string | null
}

interface CreateTaxCategoryRequest {
  name: string
  rate: number
  effectiveFrom: string
  effectiveTo?: string | null
  description?: string
}

interface UpdateTaxCategoryRequest {
  name?: string
  rate?: number
  effectiveFrom?: string
  effectiveTo?: string | null
  description?: string
}

interface SetTaxForProductsRequest {
  productIds: number[]
}

export type { TaxCategory, CreateTaxCategoryRequest, UpdateTaxCategoryRequest, SetTaxForProductsRequest }
