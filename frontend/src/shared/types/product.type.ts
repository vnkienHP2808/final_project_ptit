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

export type { ProductSummary }
