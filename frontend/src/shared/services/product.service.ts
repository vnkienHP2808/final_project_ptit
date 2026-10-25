import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type { ProductSummary } from '@/shared/types/product.type'

const productService = {
  // GET /products – dùng cho ô tìm kiếm sản phẩm khi gán mức thuế
  getList: (page: number, size: number, search?: string) =>
    http.get<ApiResponse<SpringPage<ProductSummary>>>('/products', { params: { page, size, search } })
}

export default productService
