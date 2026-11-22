import { useEffect, useState } from 'react'
import taxAlertService from '@/shared/services/tax-alert.service'
import type { TaxCheckProduct, TaxCheckResponse } from '@/shared/types/tax-alert.type'

/** Chờ người dùng ngừng gõ tên / đổi lựa chọn rồi mới hỏi AI */
const TAX_CHECK_DEBOUNCE_MS = 600

interface UseTaxCheckOptions {
  /** Chỉ kế toán, chủ doanh nghiệp (nhóm quyền "tax" của AI); vai trò khác không gọi */
  enabled: boolean
  /** Chỉ các trường luật cố định dùng tới: tên, nhóm hàng, loại thuế (mô tả không làm đổi kết quả nên không gửi) */
  product: Pick<TaxCheckProduct, 'id' | 'name' | 'category' | 'category_id' | 'tax_category_id'>
}

/**
 * Kiểm tra tức thì mức VAT của sản phẩm đang nhập (POST /ai/tax/check, chỉ luật cố định, không gọi model).
 * Gợi ý thôi: lỗi mạng, 403 hay AI chưa bật đều bỏ qua im lặng, không bao giờ chặn việc lưu.
 */
const useTaxCheck = ({ enabled, product }: UseTaxCheckOptions) => {
  const [result, setResult] = useState<TaxCheckResponse | null>(null)
  const { id, name, category, category_id, tax_category_id } = product
  const trimmedName = name.trim()
  const ready = enabled && Boolean(trimmedName) && Boolean(tax_category_id)

  useEffect(() => {
    setResult(null)
    if (!ready) return
    let cancelled = false
    const timer = setTimeout(() => {
      taxAlertService
        .check({
          id: id ?? null,
          name: trimmedName,
          category: category ?? null,
          category_id: category_id ?? null,
          tax_category_id
        })
        .then(({ data }) => !cancelled && setResult(data))
        .catch(() => undefined)
    }, TAX_CHECK_DEBOUNCE_MS)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [ready, id, trimmedName, category, category_id, tax_category_id])

  return result
}

export default useTaxCheck
export { TAX_CHECK_DEBOUNCE_MS }
