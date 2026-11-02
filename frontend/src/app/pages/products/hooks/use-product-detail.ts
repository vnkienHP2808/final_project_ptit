import { useCallback, useEffect, useState } from 'react'
import { isAxiosError } from 'axios'
import productService from '@/shared/services/product.service'
import type { ProductDetail } from '@/shared/types/product.type'
import type { DetailStatus } from '@/shared/components/detail-page'
import { getErrorMessage } from '@/shared/utils/error.util'

/** Tải chi tiết một sản phẩm cho trang /products/:id. Tải lại sau khi sửa không nháy về trạng thái đang tải. */
const useProductDetail = (productId: number) => {
  const validId = Number.isInteger(productId) && productId > 0
  const [product, setProduct] = useState<ProductDetail | null>(null)
  const [status, setStatus] = useState<DetailStatus>(validId ? 'loading' : 'not-found')
  const [errorMessage, setErrorMessage] = useState<string>()
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    if (!validId) {
      setStatus('not-found')
      return
    }
    let cancelled = false
    productService
      .getDetail(productId)
      .then((response) => {
        if (cancelled) return
        setProduct(response.data.data)
        setStatus('ready')
      })
      .catch((error: unknown) => {
        if (cancelled) return
        if (isAxiosError(error) && error.response?.status === 404) {
          setStatus('not-found')
          return
        }
        setErrorMessage(getErrorMessage(error))
        setStatus('error')
      })
    return () => {
      cancelled = true
    }
  }, [productId, validId, reloadKey])

  const reload = useCallback(() => setReloadKey((k) => k + 1), [])
  // Thử lại sau lỗi: hiện trạng thái đang tải trong lúc gọi lại
  const retry = useCallback(() => {
    setStatus('loading')
    reload()
  }, [reload])

  return { product, status, errorMessage, reload, retry }
}

export default useProductDetail
