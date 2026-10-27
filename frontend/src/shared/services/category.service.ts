import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type { Category, CreateCategoryRequest, UpdateCategoryRequest } from '@/shared/types/category.type'

// Nhánh backend CRUD nhóm hàng trả Page cho GET /categories, còn bản đang chạy trên dev trả mảng phẳng.
// Chuẩn hóa tại đây để FE không vỡ trong lúc chờ merge backend; bỏ nhánh mảng khi backend đã lên dev.
type CategoryListPayload = Category[] | SpringPage<Category>

const toPage = (payload: CategoryListPayload, size: number): SpringPage<Category> => {
  if (!Array.isArray(payload)) return payload

  return {
    content: payload,
    totalElements: payload.length,
    totalPages: payload.length > 0 ? 1 : 0,
    number: 0,
    size,
    first: true,
    last: true,
    empty: payload.length === 0
  }
}

const categoryService = {
  // GET /categories – phân trang, tìm theo tên; dùng cho bảng quản lý nhóm hàng
  getList: async (page: number, size: number, search?: string) => {
    const response = await http.get<ApiResponse<CategoryListPayload>>('/categories', {
      params: { page, size, search }
    })
    return { ...response, data: { ...response.data, data: toPage(response.data.data, size) } }
  },

  // GET /categories – tối đa 50 nhóm cho bộ lọc sản phẩm và ô chọn trong form
  getOptions: async () => {
    const response = await http.get<ApiResponse<CategoryListPayload>>('/categories', {
      params: { page: 0, size: 50 }
    })
    return { ...response, data: { ...response.data, data: toPage(response.data.data, 50) } }
  },

  // POST /categories
  create: (payload: CreateCategoryRequest) => http.post<ApiResponse<Category>>('/categories', payload),

  // PUT /categories/{id}
  update: (id: number, payload: UpdateCategoryRequest) =>
    http.put<ApiResponse<Category>>(`/categories/${id}`, payload),

  // DELETE /categories/{id} – backend chặn khi nhóm còn sản phẩm (409 CATEGORY_HAS_PRODUCTS)
  remove: (id: number) => http.delete<ApiResponse<null>>(`/categories/${id}`)
}

export default categoryService
