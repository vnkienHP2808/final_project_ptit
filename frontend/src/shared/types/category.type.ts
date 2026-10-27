// Khớp với CategoryResponse của backend (GET /api/categories)
interface Category {
  id: number
  name: string
  maxDiscountRate: number | null
}

export type { Category }
