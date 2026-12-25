import { Field, FilterBar, SearchInput, Select, type FilterChip } from '@/shared/design-system'
import type { CustomerGroup } from '@/shared/types/customer.type'
import { CUSTOMER_GROUP_META } from '../../customer.util'

interface CustomerToolbarProps {
  search: string
  group?: CustomerGroup
  total: number
  onSearchChange: (value: string) => void
  onGroupChange: (value?: CustomerGroup) => void
  onReset: () => void
}

const GROUP_OPTIONS = (Object.keys(CUSTOMER_GROUP_META) as CustomerGroup[]).map((value) => ({
  value,
  label: CUSTOMER_GROUP_META[value].label
}))

const CustomerToolbar = ({ search, group, total, onSearchChange, onGroupChange, onReset }: CustomerToolbarProps) => {
  // FilterBar chỉ bật "Xóa lọc" khi có chip, nên mỗi bộ lọc đang dùng là một chip bỏ được
  const chips: FilterChip[] = []
  if (search.trim())
    chips.push({ key: 'search', label: `Từ khóa: ${search.trim()}`, onRemove: () => onSearchChange('') })
  if (group)
    chips.push({ key: 'group', label: `Nhóm: ${CUSTOMER_GROUP_META[group].label}`, onRemove: () => onGroupChange() })

  return (
    <FilterBar chips={chips} onReset={onReset} resultLabel={`Tổng cộng ${total.toLocaleString('vi-VN')} khách hàng`}>
      <Field label='Tìm kiếm' htmlFor='customer-search' className='min-w-[240px] flex-1 basis-[280px] sm:max-w-[360px]'>
        <SearchInput
          id='customer-search'
          value={search}
          onChange={onSearchChange}
          placeholder='Tìm theo tên, mã, số điện thoại, email...'
        />
      </Field>
      <Field label='Nhóm khách' htmlFor='customer-group' className='w-[180px]'>
        <Select
          id='customer-group'
          value={group ?? ''}
          onChange={(event) => onGroupChange((event.target.value || undefined) as CustomerGroup | undefined)}
          placeholder='Tất cả nhóm'
          options={GROUP_OPTIONS}
        />
      </Field>
    </FilterBar>
  )
}

export default CustomerToolbar
