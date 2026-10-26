import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type { ProductDetail, ProductSummary } from '@/shared/types/product.type'

const productService = {
  // GET /products – dùng cho ô tìm kiếm sản phẩm khi gán mức thuế hoặc lập phiếu nhập
  getList: (page: number, size: number, search?: string) =>
    http.get<ApiResponse<SpringPage<ProductSummary>>>('/products', { params: { page, size, search } }),

  // GET /products/{id} – chi tiết sản phẩm kèm danh sách biến thể
  getDetail: (id: number) => http.get<ApiResponse<ProductDetail>>(`/products/${id}`)
}

export default productService
