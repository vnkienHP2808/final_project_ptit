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

export type {
  ProductImage,
  ProductSummary,
  ProductVariant,
  ProductDetail,
  CreateProductVariantRequest,
  CreateProductRequest,
  UpdateProductVariantRequest,
  UpdateProductRequest,
  VariantPos
}
