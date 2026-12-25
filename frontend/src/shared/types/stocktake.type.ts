// Khớp với DTO của backend cho module 08-stocktakes
type StocktakeStatus = 'DRAFT' | 'PENDING_APPROVAL' | 'APPROVED' | 'REJECTED'

interface StocktakeSummary {
  id: number
  code: string
  warehouseName: string
  /** yyyy-MM-dd */
  stocktakeDate: string
  status: StocktakeStatus
  note: string | null
  rejectReason: string | null
  createdByName: string
  approvedByName: string | null
}

interface StocktakeItem {
  id: number
  variantId: number
  sku: string
  variantName: string
  unit: string
  categoryId: number | null
  categoryName: string | null
  systemQuantity: number
  actualQuantity: number | null
  difference: number | null
}

interface StocktakeDetail {
  stocktakeResponse: StocktakeSummary
  items: StocktakeItem[]
}

interface CreateStocktakeRequest {
  warehouseId: number
  /** yyyy-MM-dd, không được là ngày tương lai */
  stocktakeDate: string
  note?: string
}

interface UpdateStocktakeItemRequest {
  variantId: number
  /** null = bỏ qua, không ghi đè số đã nhập */
  actualQuantity: number | null
}

interface UpdateStocktakeItemsRequest {
  items: UpdateStocktakeItemRequest[]
}

interface RejectStocktakeRequest {
  reason: string
}

interface StocktakeListFilters {
  warehouseId?: number
  status?: StocktakeStatus
}

export type {
  StocktakeStatus,
  StocktakeSummary,
  StocktakeItem,
  StocktakeDetail,
  CreateStocktakeRequest,
  UpdateStocktakeItemRequest,
  UpdateStocktakeItemsRequest,
  RejectStocktakeRequest,
  StocktakeListFilters
}
