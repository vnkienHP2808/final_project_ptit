// Khớp với ProductSumary/ProductDetailResponse của backend (module 03-products)
interface ProductImage {
  id: number
  fileName: string
  url: string
  isPrimary: boolean
  fileSize: number
}

// Một phần của ProductSumary trong 03-products.yaml
interface ProductSummary {
  productId: number
  name: string
  description?: string | null
  unit: string
  categoryId?: number | null
  categoryName?: string | null
  taxCategoryId?: number | null
  taxName?: string | null
  taxRate?: number | null
  totalVariant?: number
  totalQuantity?: number
  imageUrl?: string | null
}

// Một biến thể trong ProductDetailResponse
interface ProductVariant {
  productVariantId: number
  sku: string
  // Backend cho phép barcode null với dữ liệu cũ / biến thể chưa gán mã vạch
  barcode: string | null
  variantName: string
  unit: string
  attributes: Record<string, unknown> | null
  costPrice: number
  salePrice: number
  minimumStock: number
  stockQuantity: number
}

interface ProductDetail {
  productSumary: ProductSummary
  productVariantSumaries: ProductVariant[]
  images: ProductImage[]
}

interface CreateProductVariantRequest {
  sku: string
  barcode: string
  variantName: string
  attributes?: Record<string, unknown> | null
  costPrice: number
  salePrice: number
  minimumStock?: number
}

interface CreateProductRequest {
  productRequest: {
    name: string
    description?: string
    categoryId?: number | null
    unit: string
    taxCategoryId: number
  }
  createProductVariants: CreateProductVariantRequest[]
}

interface UpdateProductVariantRequest {
  // id = null/không có: thêm biến thể mới; có id: sửa biến thể hiện tại
  id?: number
  sku?: string
  barcode?: string
  variantName?: string
  attributes?: Record<string, unknown> | null
  costPrice?: number
  salePrice?: number
  minimumStock?: number
}

interface UpdateProductRequest {
  name?: string
  description?: string
  categoryId?: number | null
  unit?: string
  taxCategoryId?: number
  variants?: UpdateProductVariantRequest[]
  deleteVariantIds?: number[]
  deleteImageIds?: number[]
  primaryImageId?: number
}

// GET /variants/pos - tra cứu nhanh theo barcode ở quầy bán hàng
interface VariantPos {
  id: number
  sku: string
  barcode: string
  variantName: string
  salePrice: number
  unit: string
  maxDiscountRate: number | null
  taxRate: number | null
  // tồn kho theo kho đang bán tại thời điểm tra cứu
  instock: number
}

// Khớp ProductDraft và ProductImport* ở backend: nhập sản phẩm từ Excel/CSV (spec 2026-11-27-product-import §4)
// sku, barcode null = Java tự sinh khi xác nhận; rowNumber là số dòng trong file
interface VariantDraft {
  rowNumber: number | null
  sku: string | null
  barcode: string | null
  variantName: string
  // AI đọc file (Đợt 3) có thể thiếu giá: null để người dùng điền trong bảng
  costPrice: number | null
  salePrice: number | null
  minimumStock: number | null
}

interface ProductDraft {
  name: string
  description: string | null
  categoryName: string | null
  unit: string
  taxName: string
  variants: VariantDraft[]
}

interface ProductImportErrorRow {
  rowNumbers: number[]
  productName: string | null
  message: string
  // Đợt 3: bản nháp để sửa trong bảng; null khi lỗi xảy ra trước khi có bản nháp
  draft?: ProductDraft | null
}

// Bảng ghép cột (Đợt 2): Java trả khi AI ghép cột hoặc người dùng đã chọn cột; null khi nhận đủ cột theo tên
interface ProductImportFieldOption {
  key: string
  label: string
  required: boolean
}

interface ProductImportColumns {
  source: 'AI' | 'USER'
  headerIndex: number
  headerRowNumber: number
  headers: string[]
  columns: Record<string, number>
  missing: string[]
  fields: ProductImportFieldOption[]
}

// gửi kèm khi xem trước lại: trường -> chỉ số cột (từ 0)
interface ProductImportColumnChoice {
  headerIndex: number
  columns: Record<string, number>
}

interface ProductImportPreview {
  products: ProductDraft[]
  errorRows: ProductImportErrorRow[]
  productCount: number
  variantCount: number
  errorCount: number
  columns: ProductImportColumns | null
  // Đợt 3: AI đọc file (md, docx, PDF, txt gõ tay): bảng xem trước sửa được
  extracted?: boolean
}

// GET /products/import-options: Java có bật đọc file bằng AI không (cờ AI_PRODUCT_IMPORT_ENABLED)
interface ProductImportOptions {
  aiEnabled: boolean
}

interface ProductImportResult {
  createdCount: number
  skippedCount: number
  errors: ProductImportErrorRow[]
}

export type {
  ProductImage,
  ProductSummary,
  ProductVariant,
  ProductDetail,
  CreateProductVariantRequest,
  CreateProductRequest,
  UpdateProductVariantRequest,
  UpdateProductRequest,
  VariantPos,
  VariantDraft,
  ProductDraft,
  ProductImportErrorRow,
  ProductImportFieldOption,
  ProductImportColumns,
  ProductImportColumnChoice,
  ProductImportPreview,
  ProductImportOptions,
  ProductImportResult
}
