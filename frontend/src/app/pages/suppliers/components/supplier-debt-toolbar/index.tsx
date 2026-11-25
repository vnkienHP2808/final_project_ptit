import { Field, FilterBar, SearchInput } from '@/shared/design-system'

interface SupplierDebtToolbarProps {
  search: string
  total: number
  onSearchChange: (value: string) => void
}

const SupplierDebtToolbar = ({ search, total, onSearchChange }: SupplierDebtToolbarProps) => (
  <FilterBar resultLabel={`Đang có ${total.toLocaleString('vi-VN')} nhà cung cấp còn nợ`}>
    <Field
      label='Tìm kiếm'
      htmlFor='supplier-debt-search'
      className='min-w-[240px] flex-1 basis-[280px] sm:max-w-[360px]'
    >
      <SearchInput
        id='supplier-debt-search'
        value={search}
        onChange={onSearchChange}
        placeholder='Tìm nhà cung cấp đang có công nợ...'
      />
    </Field>
  </FilterBar>
)

export default SupplierDebtToolbar
