import { useEffect, useState } from 'react'
import { Combobox } from '@/shared/design-system'
import productService from '@/shared/services/product.service'
import type { ProductSummary } from '@/shared/types/product.type'

interface ProductSelectProps {
  value?: number
  onChange?: (value?: number, product?: ProductSummary) => void
  placeholder?: string
  disabled?: boolean
  className?: string
  status?: 'error' | 'warning'
  'aria-label'?: string
}

const productLabel = (product: ProductSummary) => `${product.name} · ${product.unit}`

// Ô chọn sản phẩm cho từng dòng phiếu nhập, tìm kiếm phía server theo tên/mã (Combobox đã chờ người dùng ngừng gõ)
const ProductSelect = ({
  value,
  onChange,
  placeholder = 'Chọn sản phẩm',
  disabled,
  className,
  status,
  'aria-label': ariaLabel = 'Sản phẩm'
}: ProductSelectProps) => {
  const [products, setProducts] = useState<ProductSummary[]>([])
  const [search, setSearch] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [selected, setSelected] = useState<ProductSummary | null>(null)

  useEffect(() => {
    let isCancelled = false
    setIsLoading(true)

    const fetchProducts = async () => {
      try {
        const response = await productService.getList(0, 100, search.trim() || undefined)
        if (!isCancelled) setProducts(response.data.data.content)
      } catch {
        if (!isCancelled) setProducts([])
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchProducts()
    return () => {
      isCancelled = true
    }
  }, [search])

  useEffect(() => {
    if (!value) {
      setSelected(null)
      return
    }
    if (selected?.productId === value) return
    setSelected(products.find((product) => product.productId === value) ?? null)
  }, [value, selected, products])

  return (
    <div className={className}>
      <Combobox<ProductSummary>
        aria-label={ariaLabel}
        value={value && selected?.productId === value ? selected : null}
        onChange={(product) => {
          setSelected(product)
          onChange?.(product?.productId, product ?? undefined)
        }}
        options={products}
        getLabel={productLabel}
        getKey={(product) => product.productId}
        onSearch={setSearch}
        loading={isLoading}
        placeholder={placeholder}
        emptyText='Không tìm thấy sản phẩm'
        disabled={disabled}
        error={status === 'error'}
      />
    </div>
  )
}

export default ProductSelect
