import { Combobox, Field, FilterBar, SearchInput, type FilterChip } from '@/shared/design-system'
import type { Category } from '@/shared/types/category.type'

interface ProductToolbarProps {
  search: string
  categoryId?: number
  categories: Category[]
  isCategoryLoading: boolean
  total: number
  onSearchChange: (value: string) => void
  onCategoryChange: (value?: number) => void
  onReset: () => void
}

const ProductToolbar = ({
  search,
  categoryId,
  categories,
  isCategoryLoading,
  total,
  onSearchChange,
  onCategoryChange,
  onReset
}: ProductToolbarProps) => {
  const selectedCategory = categories.find((category) => category.id === categoryId) ?? null

  // Mỗi bộ lọc đang bật hiện thành một thẻ; có thẻ thì nút "Xóa lọc" mới bấm được
  const chips: FilterChip[] = []
  if (search) chips.push({ key: 'search', label: `Từ khóa: ${search}`, onRemove: () => onSearchChange('') })
  if (categoryId !== undefined) {
    chips.push({
      key: 'category',
      label: `Nhóm: ${selectedCategory?.name ?? categoryId}`,
      onRemove: () => onCategoryChange(undefined)
    })
  }

  return (
    <FilterBar resultLabel={`${total.toLocaleString('vi-VN')} sản phẩm`} chips={chips} onReset={onReset}>
      <Field label='Tìm sản phẩm' htmlFor='product-search' style={{ flex: '1 1 280px', maxWidth: 360 }}>
        <SearchInput
          id='product-search'
          value={search}
          onChange={onSearchChange}
          placeholder='Tìm theo tên sản phẩm...'
        />
      </Field>
      <Field label='Nhóm sản phẩm' style={{ width: 200, maxWidth: '100%' }}>
        <Combobox<Category>
          aria-label='Nhóm sản phẩm'
          value={selectedCategory}
          onChange={(category) => onCategoryChange(category?.id)}
          options={categories}
          getKey={(category) => category.id}
          getLabel={(category) => category.name}
          loading={isCategoryLoading}
          placeholder='Tất cả nhóm'
          emptyText='Không có nhóm phù hợp'
        />
      </Field>
    </FilterBar>
  )
}

export default ProductToolbar
