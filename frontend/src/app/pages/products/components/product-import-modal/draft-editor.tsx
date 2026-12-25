import { useLayoutEffect, useRef, useState } from 'react'
import { Button, DataTable, Input, Textarea, type DataColumn } from '@/shared/design-system'
import type { ProductDraft, VariantDraft } from '@/shared/types/product.type'
import { formatPrice, isPriceInProgress, parsePrice, rowError, type EditableDraft } from './draft-editor.util'

interface DraftEditorProps {
  items: EditableDraft[]
  disabled: boolean
  onChange: (items: EditableDraft[]) => void
}

// mỗi dòng bảng là một biến thể; tên, ĐVT, thuế là của sản phẩm nên sửa ở dòng nào cũng đổi cho cả sản phẩm
interface EditorRow {
  key: string
  item: EditableDraft
  variant: VariantDraft
  variantIndex: number
}

// nhóm hàng và biến thể cũng sửa được: AI lấy nhóm từ tiêu đề mục của file, có thể không khớp nhóm trong ERP
type ProductField = 'name' | 'unit' | 'taxName' | 'categoryName'
type PriceField = 'costPrice' | 'salePrice'

// tổng độ rộng các cột cố định (866 px) cộng khoảng 180 px cho cột tên; nhỏ hơn bề rộng bảng trong hộp thoại xl
const EDITOR_MIN_WIDTH = 1046

interface NameInputProps {
  label: string
  value: string
  disabled: boolean
  onChange: (value: string) => void
}

// một dòng cao đúng bằng ô nhập cỡ sm (28 px): 18 px chữ + 2 × 4 px lề + 2 × 1 px viền
const NAME_STYLE = {
  minHeight: 'var(--control-h-sm)',
  padding: '4px 10px',
  fontSize: 'var(--text-sm)',
  lineHeight: '18px',
  resize: 'none',
  overflow: 'hidden'
} as const

// Tên sản phẩm thường dài ("Nước giặt OMO Matic cửa trước 2,9kg"): ô xuống dòng và cao theo chữ thay vì cắt mất cuối
// tên. Tên chỉ có một dòng nên Enter không xuống dòng, chữ dán nhiều dòng thì nối lại bằng dấu cách.
const NameInput = ({ label, value, disabled, onChange }: NameInputProps) => {
  const ref = useRef<HTMLTextAreaElement>(null)
  useLayoutEffect(() => {
    const box = ref.current
    if (!box) return
    const fit = () => {
      box.style.height = 'auto'
      box.style.height = `${box.scrollHeight + box.offsetHeight - box.clientHeight}px`
    }
    fit()
    // đổi cỡ cửa sổ thì cột tên đổi bề rộng, số dòng đổi theo
    window.addEventListener('resize', fit)
    return () => window.removeEventListener('resize', fit)
  }, [value])
  return (
    <Textarea
      ref={ref}
      rows={1}
      // ô nhiều dòng mặc định bật kiểm chính tả: trình duyệt gạch đỏ gần hết chữ tiếng Việt
      spellCheck={false}
      aria-label={label}
      value={value}
      disabled={disabled}
      style={NAME_STYLE}
      onKeyDown={(event) => {
        if (event.key === 'Enter' && !event.nativeEvent.isComposing) event.preventDefault()
      }}
      onChange={(event) => onChange(event.target.value.replace(/\s*[\r\n]+\s*/g, ' '))}
    />
  )
}

interface PriceInputProps {
  label: string
  value: number | null
  disabled: boolean
  onChange: (value: number | null) => void
}

// Ô giữ nguyên chữ đang gõ ("2," khi gõ 2,5); giá trị đổi từ ngoài (Kiểm tra lại trả bản nháp mới) thì hiện lại theo
// giá trị đó. Chữ không đọc được thì đỏ ô, giá gửi đi là null; riêng số hàng nghìn đang gõ dở ("1.200." khi gõ
// 1.200.000) chỉ đỏ khi rời ô.
const PriceInput = ({ label, value, disabled, onChange }: PriceInputProps) => {
  const [text, setText] = useState(() => formatPrice(value))
  const [shown, setShown] = useState(value)
  const [focused, setFocused] = useState(false)
  if (value !== shown) {
    setShown(value)
    if (parsePrice(text) !== value) setText(formatPrice(value))
  }
  const invalid = text.trim() !== '' && parsePrice(text) === null && !(focused && isPriceInProgress(text))
  return (
    <Input
      size='sm'
      numeric
      inputMode='decimal'
      aria-label={label}
      value={text}
      disabled={disabled}
      error={invalid}
      title={invalid ? 'Giá không đọc được, ví dụ 28.000 hoặc 12.500,5' : undefined}
      onFocus={() => setFocused(true)}
      onBlur={() => setFocused(false)}
      onChange={(event) => {
        const next = parsePrice(event.target.value)
        setText(event.target.value)
        setShown(next)
        onChange(next)
      }}
    />
  )
}

// Đợt 3 (spec 2026-11-27-product-import §7): AI có thể đọc sai nên cho sửa tên, ĐVT, thuế, giá ngay trong bảng
const DraftEditor = ({ items, disabled, onChange }: DraftEditorProps) => {
  const [bulkTax, setBulkTax] = useState('')

  const update = (key: string, change: (draft: ProductDraft) => ProductDraft) =>
    onChange(items.map((item) => (item.key === key ? { ...item, draft: change(item.draft) } : item)))

  const setProductField = (key: string, field: ProductField, value: string) =>
    update(key, (draft) => ({ ...draft, [field]: value }))

  const setPrice = (key: string, variantIndex: number, field: PriceField, value: number | null) =>
    update(key, (draft) => ({
      ...draft,
      variants: draft.variants.map((variant, i) => (i === variantIndex ? { ...variant, [field]: value } : variant))
    }))

  const setVariantName = (key: string, variantIndex: number, value: string) =>
    update(key, (draft) => ({
      ...draft,
      variants: draft.variants.map((variant, i) => (i === variantIndex ? { ...variant, variantName: value } : variant))
    }))

  // bảng giá thường không ghi thuế: điền một lần cho mọi dòng còn trống, dòng đã có thuế giữ nguyên
  const fillTax = () => {
    const tax = bulkTax.trim()
    if (!tax) return
    onChange(
      items.map((item) => (item.draft.taxName?.trim() ? item : { ...item, draft: { ...item.draft, taxName: tax } }))
    )
  }

  const rows: EditorRow[] = items.flatMap((item) =>
    item.draft.variants.map((variant, variantIndex) => ({
      key: `${item.key}-${variantIndex}`,
      item,
      variant,
      variantIndex
    }))
  )
  const label = (row: EditorRow, what: string) => `${what} dòng ${row.variant.rowNumber ?? row.key}`

  const textCell = (row: EditorRow, field: ProductField, what: string) => (
    <Input
      size='sm'
      aria-label={label(row, what)}
      value={row.item.draft[field] ?? ''}
      disabled={disabled}
      onChange={(event) => setProductField(row.item.key, field, event.target.value)}
    />
  )

  const priceCell = (row: EditorRow, field: PriceField, what: string) => (
    <PriceInput
      label={label(row, what)}
      value={row.variant[field]}
      disabled={disabled}
      onChange={(value) => setPrice(row.item.key, row.variantIndex, field, value)}
    />
  )

  // Độ rộng tính cho hộp thoại xl (bảng khoảng 1.060 px): cột tên lấy phần còn lại (khoảng 195 px); khung hẹp hơn
  // EDITOR_MIN_WIDTH thì bảng cuộn ngang thay vì bóp cột làm cắt chữ ("55.000" thành "55.0")
  const columns: DataColumn<EditorRow>[] = [
    { key: 'rowNumber', title: 'Dòng', width: 44, align: 'num', render: (row) => row.variant.rowNumber ?? '-' },
    {
      key: 'name',
      title: 'Sản phẩm',
      render: (row) => (
        <NameInput
          label={label(row, 'Tên sản phẩm')}
          value={row.item.draft.name ?? ''}
          disabled={disabled}
          onChange={(value) => setProductField(row.item.key, 'name', value)}
        />
      )
    },
    {
      key: 'variantName',
      title: 'Biến thể',
      width: 110,
      render: (row) => (
        <Input
          size='sm'
          aria-label={label(row, 'Biến thể')}
          value={row.variant.variantName ?? ''}
          disabled={disabled}
          onChange={(event) => setVariantName(row.item.key, row.variantIndex, event.target.value)}
        />
      )
    },
    {
      key: 'categoryName',
      title: 'Nhóm hàng',
      width: 120,
      render: (row) => textCell(row, 'categoryName', 'Nhóm hàng')
    },
    { key: 'unit', title: 'ĐVT', width: 72, render: (row) => textCell(row, 'unit', 'Đơn vị tính') },
    { key: 'taxName', title: 'Thuế', width: 124, render: (row) => textCell(row, 'taxName', 'Thuế') },
    { key: 'costPrice', title: 'Giá nhập', width: 108, render: (row) => priceCell(row, 'costPrice', 'Giá nhập') },
    { key: 'salePrice', title: 'Giá bán', width: 108, render: (row) => priceCell(row, 'salePrice', 'Giá bán') },
    {
      key: 'error',
      title: 'Lỗi',
      width: 180,
      render: (row) => {
        if (!row.item.error) return <span className='text-text-muted text-xs'>Hợp lệ</span>
        const own = rowError(
          row.item.error,
          row.item.draft.variants.map((variant) => variant.rowNumber),
          row.variantIndex
        )
        // dòng biến thể không có lỗi riêng của sản phẩm lỗi: lỗi chung đã hiện ở dòng đầu của sản phẩm
        return own ? (
          <span className='text-status-danger-fg text-xs'>{own}</span>
        ) : (
          <span className='text-text-muted text-xs'>Xem lỗi ở dòng đầu</span>
        )
      }
    }
  ]

  return (
    <div className='flex flex-col gap-2'>
      <div className='flex items-center gap-2'>
        <Input
          size='sm'
          aria-label='Thuế cho dòng còn trống'
          placeholder='Thuế cho dòng còn trống, vd 8%'
          value={bulkTax}
          disabled={disabled}
          onChange={(event) => setBulkTax(event.target.value)}
        />
        <Button size='sm' onClick={fillTax} disabled={disabled || !bulkTax.trim()}>
          Điền thuế
        </Button>
      </div>
      {/* lề ô 6 px thay vì 14 px của bảng thường: 9 cột ô nhập, lề mặc định ăn mất khoảng 250 px */}
      <div className='[&_td]:px-1.5 [&_th]:px-1.5'>
        <DataTable<EditorRow>
          compact
          maxHeight={320}
          minWidth={EDITOR_MIN_WIDTH}
          rowKey={(row) => row.key}
          columns={columns}
          rows={rows}
        />
      </div>
    </div>
  )
}

export default DraftEditor
