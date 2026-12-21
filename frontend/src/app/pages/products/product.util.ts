import type { ProductVariant } from '@/shared/types/product.type'
const formatTaxRate = (value?: number | null) => {
  if (value === null || value === undefined) return '—'
  return `${Number(value).toLocaleString('vi-VN')}%`
}

const formatStock = (value?: number | null) => {
  if (value === null || value === undefined) return '0'
  return Number(value).toLocaleString('vi-VN')
}

const formatFileSize = (bytes: number) => {
  if (!bytes) return '0 KB'
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

// Giá trị thuộc tính có thể là object lồng nhau (vd nhóm "Giá trị dinh dưỡng trong 100ml")
const formatAttributeValue = (value: unknown): string => {
  if (value === null || value === undefined) return ''
  if (Array.isArray(value)) {
    return value
      .map((item) => formatAttributeValue(item))
      .filter(Boolean)
      .join(', ')
  }
  if (typeof value === 'object') {
    return Object.entries(value as Record<string, unknown>)
      .map(([key, nested]) => {
        const text = formatAttributeValue(nested)
        return text ? `${key}: ${text}` : ''
      })
      .filter(Boolean)
      .join(' · ')
  }
  return String(value).trim()
}

// Thuộc tính biến thể lưu dạng JSON object; trả các cặp nhãn/giá trị đã bỏ ô rỗng, giữ thứ tự khai báo
const getAttributeEntries = (
  attributes: Record<string, unknown> | null | undefined
): { label: string; value: string }[] => {
  if (!attributes) return []
  return Object.entries(attributes)
    .map(([label, value]) => ({ label, value: formatAttributeValue(value) }))
    .filter((entry) => entry.value !== '')
}

// Dạng văn bản một dòng gọn "key: value · ..."
const formatAttributes = (attributes: Record<string, unknown> | null | undefined) => {
  const entries = getAttributeEntries(attributes)
  if (entries.length === 0) return '—'
  return entries.map(({ label, value }) => `${label}: ${value}`).join(' · ')
}

const getStockTone = (quantity?: number | null) => {
  const value = Number(quantity ?? 0)
  if (value <= 0) return 'text-red-600'
  if (value <= 10) return 'text-amber-600'
  return 'text-green-600'
}

// Trạng thái tồn của cả sản phẩm cho badge đầu trang chi tiết: hết hàng khi tổng tồn ≤ 0,
// sắp hết khi có biến thể chạm mức tồn tối thiểu đã cấu hình
const countBelowMinimum = (variants: ProductVariant[]) =>
  variants.filter((v) => Number(v.minimumStock ?? 0) > 0 && Number(v.stockQuantity ?? 0) <= Number(v.minimumStock))
    .length

const getStockStatus = (totalQuantity: number | null | undefined, variants: ProductVariant[]) => {
  if (Number(totalQuantity ?? 0) <= 0) return 'OUT'
  return countBelowMinimum(variants) > 0 ? 'LOW' : 'IN_STOCK'
}

// Giá trị tồn theo giá vốn: Σ tồn × giá vốn của từng biến thể
const getStockValue = (variants: ProductVariant[]) =>
  variants.reduce((sum, v) => sum + Number(v.stockQuantity ?? 0) * Number(v.costPrice ?? 0), 0)

const parseAttributes = (raw: string): Record<string, unknown> | null => {
  const value = raw.trim()
  if (!value) return null
  const parsed: unknown = JSON.parse(value)
  if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) {
    throw new Error('Thuộc tính phải là JSON object, ví dụ {"volume_ml": 500}')
  }
  return parsed as Record<string, unknown>
}

export {
  formatTaxRate,
  formatStock,
  formatFileSize,
  formatAttributes,
  getAttributeEntries,
  getStockTone,
  parseAttributes,
  countBelowMinimum,
  getStockStatus,
  getStockValue
}
