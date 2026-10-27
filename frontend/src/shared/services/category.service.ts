import http from '@/shared/services/http.service'
import type { ApiResponse } from '@/shared/types/http.type'
import type { Category } from '@/shared/types/category.type'

const categoryService = {
  // GET /categories - danh mục sản phẩm dùng cho bộ lọc và form sản phẩm
  getList: () => http.get<ApiResponse<Category[]>>('/categories')
}

export default categoryService
