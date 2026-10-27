// Khớp với CategoryResponse của backend (GET /api/categories)
interface Category {
  id: number
  name: string
  maxDiscountRate: number | null
  productCount: number
  createdAt: string
  updatedAt: string
}

// POST /api/categories
interface CreateCategoryRequest {
  name: string
  maxDiscountRate: number | null
}

// PUT /api/categories/{id} – gửi đủ trường; maxDiscountRate = null nghĩa là bỏ giới hạn
interface UpdateCategoryRequest {
  name: string
  maxDiscountRate: number | null
}

export type { Category, CreateCategoryRequest, UpdateCategoryRequest }
