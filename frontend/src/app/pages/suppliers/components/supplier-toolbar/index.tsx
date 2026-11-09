import { Field, FilterBar, SearchInput, Select } from '@/shared/design-system'
import type { SupplierStatus } from '@/shared/types/supplier.type'
import { SUPPLIER_STATUS_META } from '../../supplier.util'

interface SupplierToolbarProps {
  search: string
  status?: SupplierStatus
  total: number
  onSearchChange: (value: string) => void
  onStatusChange: (value?: SupplierStatus) => void
}

const STATUS_OPTIONS = (Object.keys(SUPPLIER_STATUS_META) as SupplierStatus[]).map((value) => ({
  value,
  label: SUPPLIER_STATUS_META[value].label
}))

const SupplierToolbar = ({ search, status, total, onSearchChange, onStatusChange }: SupplierToolbarProps) => (
  <FilterBar resultLabel={`Tổng cộng ${total.toLocaleString('vi-VN')} nhà cung cấp`}>
    <Field label='Tìm kiếm' htmlFor='supplier-search' className='min-w-[240px] flex-1 basis-[280px] sm:max-w-[360px]'>
      <SearchInput
        id='supplier-search'
        value={search}
        onChange={onSearchChange}
        placeholder='Tìm theo tên, mã, mã số thuế...'
      />
    </Field>
    <Field label='Trạng thái' htmlFor='supplier-status' className='w-[180px]'>
      {/* Lựa chọn trống thay cho nút xóa (allowClear) của Select cũ */}
      <Select
        id='supplier-status'
        value={status ?? ''}
        onChange={(event) => onStatusChange((event.target.value || undefined) as SupplierStatus | undefined)}
        placeholder='Tất cả trạng thái'
        options={STATUS_OPTIONS}
      />
    </Field>
  </FilterBar>
)

export default SupplierToolbar
