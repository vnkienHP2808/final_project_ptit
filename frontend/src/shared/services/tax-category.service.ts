import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type {
  CreateTaxCategoryRequest,
  SetTaxForProductsRequest,
  TaxCategory,
  UpdateTaxCategoryRequest
} from '@/shared/types/tax-category.type'

const taxCategoryService = {
  // GET /tax-categories – danh sách phân trang, backend sắp theo thuế suất tăng dần
  getList: (page: number, size: number) =>
    http.get<ApiResponse<SpringPage<TaxCategory>>>('/tax-categories', { params: { page, size } }),

  // POST /tax-categories
  create: (payload: CreateTaxCategoryRequest) => http.post<ApiResponse<TaxCategory>>('/tax-categories', payload),

  // PUT /tax-categories/{id}
  update: (id: number, payload: UpdateTaxCategoryRequest) =>
    http.put<ApiResponse<TaxCategory>>(`/tax-categories/${id}`, payload),

  // PUT /tax-categories/{id}/products – gán mức thuế cho danh sách sản phẩm
  setTaxForProducts: (id: number, payload: SetTaxForProductsRequest) =>
    http.put<ApiResponse<null>>(`/tax-categories/${id}/products`, payload),

  // DELETE /tax-categories/{id} – xóa cứng hoặc đóng hiệu lực tùy mức thuế đã dùng hay chưa
  remove: (id: number) => http.delete<ApiResponse<null>>(`/tax-categories/${id}`)
}

export default taxCategoryService
