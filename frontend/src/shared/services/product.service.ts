import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type {
  CreateProductRequest,
  ProductDetail,
  ProductDraft,
  ProductImportColumnChoice,
  ProductImportOptions,
  ProductImportPreview,
  ProductImportResult,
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

// Xác nhận nhập 500 dòng đo được 9,1 s, sát mức chờ mặc định 10 s; 60 s bằng proxy_read_timeout mặc định của nginx
export const IMPORT_CONFIRM_TIMEOUT_MS = 60_000
// Java có thể đang chờ AI: ghép cột tới 15 s (Đợt 2), đọc file hoặc ảnh tới 60 s (Đợt 3–4). FE chờ lâu hơn Java để
// người dùng nhận câu báo của Java ("Chưa đọc được file bằng AI") thay vì lỗi mạng
export const IMPORT_PREVIEW_TIMEOUT_MS = 75_000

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
    http.get<ApiResponse<VariantPos>>('/variants/pos', { params: { keysearch, warehouseId } }),

  // GET /products/import-options - Java có bật đọc file bằng AI không, để hộp thoại nhập mô tả đúng loại file đọc được
  getImportOptions: () => http.get<ApiResponse<ProductImportOptions>>('/products/import-options'),

  // GET /products/import-template - file Excel mẫu để nhập sản phẩm
  downloadImportTemplate: () => http.get<Blob>('/products/import-template', { responseType: 'blob' }),

  // POST /products/import-preview - đọc file, chưa ghi DB. columns: cột người dùng chọn ở bảng ghép cột (xem trước lại).
  // Không tự đặt Content-Type để trình duyệt tự thêm boundary cho multipart
  previewImport: (file: File, columns?: ProductImportColumnChoice) => {
    const formData = new FormData()
    formData.append('file', file)
    if (columns) formData.append('columns', JSON.stringify(columns))
    return http.post<ApiResponse<ProductImportPreview>>('/products/import-preview', formData, {
      headers: { 'Content-Type': undefined },
      timeout: IMPORT_PREVIEW_TIMEOUT_MS
    })
  },

  // POST /products/import-confirm - Java kiểm tra lại rồi tạo các sản phẩm hợp lệ; chờ lâu hơn mặc định (xem hằng số)
  confirmImport: (products: ProductDraft[]) =>
    http.post<ApiResponse<ProductImportResult>>(
      '/products/import-confirm',
      { products },
      { timeout: IMPORT_CONFIRM_TIMEOUT_MS }
    ),

  // POST /products/import-check - kiểm lại bản đã sửa trong bảng (file AI đọc), chưa ghi DB
  checkImport: (products: ProductDraft[]) =>
    http.post<ApiResponse<ProductImportPreview>>(
      '/products/import-check',
      { products },
      { timeout: IMPORT_CONFIRM_TIMEOUT_MS }
    )
}

export default productService
