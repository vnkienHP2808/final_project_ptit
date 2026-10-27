import { useCallback, useEffect, useState } from 'react'
import categoryService from '@/shared/services/category.service'
import type { Category } from '@/shared/types/category.type'
import { getErrorMessage } from '@/shared/utils/error.util'

// Danh mục sản phẩm dùng chung cho bộ lọc, form tạo/sửa và bộ lọc kiểm kê
const useProductCategories = () => {
  const [categories, setCategories] = useState<Category[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCancelled = false
    setIsLoading(true)
    setLoadError(null)

    const fetchCategories = async () => {
      try {
        const response = await categoryService.getOptions()
        if (!isCancelled) setCategories(response.data.data.content)
      } catch (error) {
        if (!isCancelled) setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchCategories()
    return () => {
      isCancelled = true
    }
  }, [reloadKey])

  const reload = useCallback(() => setReloadKey((key) => key + 1), [])

  return { categories, isLoading, loadError, reload }
}

export default useProductCategories
