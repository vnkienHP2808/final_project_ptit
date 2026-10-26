// Một phần của ProductSumary trong 03-products.yaml – đủ dùng cho ô chọn sản phẩm
interface ProductSummary {
  productId: number
  name: string
  description?: string | null
  unit: string
  categoryName?: string | null
  taxName?: string | null
  taxRate?: number | null
  totalVariant?: number
  totalQuantity?: number
  imageUrl?: string | null
}

// Một biến thể trong ProductDetailResponse – dùng khi lập phiếu nhập
interface ProductVariant {
  productVariantId: number
  sku: string
  barcode: string
  variantName: string
  unit: string
  attributes: Record<string, unknown>
  costPrice: number
  salePrice: number
  stockQuantity: number
}

interface ProductDetail {
  productSumary: ProductSummary
  productVariantSumaries: ProductVariant[]
}

export type { ProductSummary, ProductVariant, ProductDetail }
