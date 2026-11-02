import { useState } from 'react'
import { Combobox } from '@/shared/design-system'
import aiService from '@/shared/services/ai.service'
import { describeAiError } from '@/shared/services/ai-errors'
import type { ChatProduct } from '@/shared/types/ai.type'
import type { ContextProduct } from '../../assistant.type'
import { MAX_CONTEXT_PRODUCTS } from '../../assistant.util'

interface ProductPickerProps {
  selected: ContextProduct[]
  onAdd: (product: ChatProduct) => void
  disabled?: boolean
}

const productLabel = (p: ChatProduct) => (p.variants[0] ? `${p.name} · ${p.variants[0].sku}` : p.name)

/** Ô chọn sản phẩm làm ngữ cảnh (product_ids), tối đa 3; danh sách lấy từ GET /ai/chat/products */
const ProductPicker = ({ selected, onAdd, disabled = false }: ProductPickerProps) => {
  const [options, setOptions] = useState<ChatProduct[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const full = selected.length >= MAX_CONTEXT_PRODUCTS

  const search = async (q: string) => {
    setLoading(true)
    setError(null)
    try {
      const found = await aiService.listProducts(q)
      setOptions(found.filter((p) => !selected.some((s) => s.id === p.id)))
    } catch (e) {
      setOptions([])
      setError(describeAiError(e).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className='w-[260px] max-w-full'>
      <Combobox<ChatProduct>
        aria-label='Thêm sản phẩm'
        value={null}
        onChange={(p) => {
          if (p && !full) onAdd(p)
        }}
        options={options}
        getLabel={productLabel}
        getKey={(p) => p.id}
        onSearch={(q) => void search(q)}
        loading={loading}
        disabled={disabled || full}
        placeholder={full ? 'Đã chọn đủ 3 sản phẩm' : 'Thêm sản phẩm (tối đa 3)'}
        emptyText={error ?? 'Gõ tên hoặc SKU để tìm sản phẩm'}
      />
    </div>
  )
}

export default ProductPicker
