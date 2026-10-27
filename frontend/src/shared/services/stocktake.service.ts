import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type {
  CreateStocktakeRequest,
  RejectStocktakeRequest,
  StocktakeDetail,
  StocktakeListFilters,
  StocktakeSummary,
  UpdateStocktakeItemRequest
} from '@/shared/types/stocktake.type'

const stocktakeService = {
  // GET /stocktakes - phân trang, lọc theo kho và trạng thái
  getList: (page: number, size: number, filters: StocktakeListFilters) =>
    http.get<ApiResponse<SpringPage<StocktakeSummary>>>('/stocktakes', {
      params: { page, size, ...filters }
    }),

  // GET /stocktakes/{id} - chi tiết phiếu, có thể lọc biến thể theo nhóm sản phẩm
  getDetail: (id: number, categoryId?: number) =>
    http.get<ApiResponse<StocktakeDetail>>(`/stocktakes/${id}`, { params: { categoryId } }),

  // DELETE /stocktakes/{id} - xóa phiếu nháp
  remove: (id: number) => http.delete<ApiResponse<null>>(`/stocktakes/${id}`),

  // POST /stocktakes - tạo phiếu DRAFT và chốt tồn hệ thống
  create: (payload: CreateStocktakeRequest) => http.post<ApiResponse<StocktakeDetail>>('/stocktakes', payload),

  // PUT /stocktakes/{id}/items - nhập số đếm thực tế (chỉ DRAFT/REJECTED)
  updateItems: (id: number, items: UpdateStocktakeItemRequest[]) =>
    http.put<ApiResponse<StocktakeDetail>>(`/stocktakes/${id}/items`, { items }),

  // PUT /stocktakes/{id}/submit - gửi duyệt
  submit: (id: number) => http.put<ApiResponse<null>>(`/stocktakes/${id}/submit`),

  // PUT /stocktakes/{id}/approve - duyệt và điều chỉnh tồn kho
  approve: (id: number) => http.put<ApiResponse<null>>(`/stocktakes/${id}/approve`),

  // PUT /stocktakes/{id}/reject - từ chối kèm lý do
  reject: (id: number, payload: RejectStocktakeRequest) =>
    http.put<ApiResponse<null>>(`/stocktakes/${id}/reject`, payload)
}

export default stocktakeService
