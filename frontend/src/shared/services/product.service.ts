import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type {
  CreateProductRequest,
  ProductDetail,
  ProductSummary,
  UpdateProductRequest,
  VariantPos
} from '@/shared/types/product.type'

// Backend nhận multipart/form-data: part "data" là JSON, part "images" là danh sách file
const toFormData = (payload: CreateProductRequest | UpdateProductRequest, images: File[]) => {
  const formData = new FormData()
  formData.append('data', new Blob([JSON.stringify(payload)], { type: 'application/json' }))
  images.forEach((image) => formData.append('images', image))
  return formData
}

const productService = {
  // GET /products - phân trang, tìm theo tên, lọc theo nhóm sản phẩm
  getList: (page: number, size: number, search?: string, categoryId?: number) =>
    http.get<ApiResponse<SpringPage<ProductSummary>>>('/products', {
      params: { page, size, search, categoryId }
    }),

  // GET /products/{id} - chi tiết sản phẩm kèm biến thể và ảnh
  getDetail: (id: number) => http.get<ApiResponse<ProductDetail>>(`/products/${id}`),

  // POST /products - multipart/form-data
  create: (payload: CreateProductRequest, images: File[]) =>
    http.post<ApiResponse<ProductDetail>>('/products', toFormData(payload, images)),

  // PUT /products/{id} - multipart/form-data
  update: (id: number, payload: UpdateProductRequest, images: File[]) =>
    http.put<ApiResponse<ProductDetail>>(`/products/${id}`, toFormData(payload, images)),

  // DELETE /products/{id} - xóa mềm
  remove: (id: number) => http.delete<ApiResponse<null>>(`/products/${id}`),

  // GET /variants/pos?keysearch=...&warehouseId=... - quét barcode ở quầy POS kèm tồn kho
  getVariantPos: (keysearch: string, warehouseId: number) =>
    http.get<ApiResponse<VariantPos>>('/variants/pos', { params: { keysearch, warehouseId } })
}

export default productService
