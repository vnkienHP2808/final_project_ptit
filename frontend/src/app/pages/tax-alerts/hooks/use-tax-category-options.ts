import { useEffect, useMemo, useState } from 'react'
import taxCategoryService from '@/shared/services/tax-category.service'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import { TAX_CATEGORY_FETCH_SIZE } from '../tax-alert.constant'

/**
 * Danh mục loại thuế của ERP (Java chỉ có loại thuế GTGT) để hiện tên loại thuế trong bảng và làm hộp chọn
 * "Chọn mức khác". Lỗi tải không chặn trang: bảng vẫn hiện thuế suất do AI trả về.
 */
const useTaxCategoryOptions = () => {
  const [categories, setCategories] = useState<TaxCategory[]>([])
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    taxCategoryService
      .getList(0, TAX_CATEGORY_FETCH_SIZE)
      .then((response) => !cancelled && setCategories(response.data.data.content))
      .catch(() => !cancelled && setCategories([]))
      .finally(() => !cancelled && setIsLoading(false))
    return () => {
      cancelled = true
    }
  }, [])

  const byId = useMemo(() => new Map(categories.map((category) => [category.id, category])), [categories])
  return { categories, byId, isLoading }
}

export default useTaxCategoryOptions
