import { useEffect, useMemo, useState } from 'react'
import { Select, Spin } from 'antd'
import productService from '@/shared/services/product.service'
import type { ProductSummary } from '@/shared/types/product.type'

interface ProductSelectProps {
  value?: number
  onChange?: (value?: number, product?: ProductSummary) => void
  placeholder?: string
  disabled?: boolean
  className?: string
  status?: 'error' | 'warning'
}

// Ô chọn sản phẩm cho từng dòng phiếu nhập, tìm kiếm phía server theo tên/mã
const ProductSelect = ({
  value,
  onChange,
  placeholder = 'Chọn sản phẩm',
  disabled,
  className,
  status
}: ProductSelectProps) => {
  const [products, setProducts] = useState<ProductSummary[]>([])
  const [search, setSearch] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [selected, setSelected] = useState<ProductSummary | null>(null)

  useEffect(() => {
    let isCancelled = false
    setIsLoading(true)

    const timer = window.setTimeout(
      async () => {
        try {
          const response = await productService.getList(0, 100, search.trim() || undefined)
          if (!isCancelled) setProducts(response.data.data.content)
        } catch {
          if (!isCancelled) setProducts([])
        } finally {
          if (!isCancelled) setIsLoading(false)
        }
      },
      search ? 350 : 0
    )

    return () => {
      isCancelled = true
      window.clearTimeout(timer)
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

  const options = useMemo(() => {
    const list = products.map((product) => ({
      value: product.productId,
      label: `${product.name} · ${product.unit}`
    }))
    if (selected && !list.some((option) => option.value === selected.productId)) {
      list.unshift({ value: selected.productId, label: `${selected.name} · ${selected.unit}` })
    }
    return list
  }, [products, selected])

  return (
    <Select<number | undefined>
      value={value}
      onChange={(nextValue) => {
        const product = products.find((item) => item.productId === nextValue)
        setSelected(product ?? null)
        onChange?.(nextValue, product)
      }}
      showSearch
      filterOption={false}
      onSearch={setSearch}
      options={options}
      loading={isLoading}
      placeholder={placeholder}
      disabled={disabled}
      className={className}
      status={status}
      notFoundContent={isLoading ? <Spin size='small' /> : 'Không tìm thấy sản phẩm'}
    />
  )
}

export default ProductSelect
