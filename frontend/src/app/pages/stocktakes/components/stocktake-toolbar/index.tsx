import { Field, FilterBar, Select, type FilterChip } from '@/shared/design-system'
import type { Warehouse } from '@/shared/types/warehouse.type'
import type { StocktakeListFilters, StocktakeStatus } from '@/shared/types/stocktake.type'
import { STOCKTAKE_STATUS_META, STOCKTAKE_STATUS_OPTIONS } from '../../stocktake.util'

interface StocktakeToolbarProps {
  filters: StocktakeListFilters
  warehouses: Warehouse[]
  isWarehouseLoading: boolean
  total: number
  onChange: (patch: Partial<StocktakeListFilters>) => void
  onReset: () => void
}

const warehouseLabel = (warehouse: Warehouse) => (warehouse.isDefault ? `${warehouse.name} (mặc định)` : warehouse.name)

const StocktakeToolbar = ({
  filters,
  warehouses,
  isWarehouseLoading,
  total,
  onChange,
  onReset
}: StocktakeToolbarProps) => {
  // FilterBar chỉ bật "Xóa lọc" khi có chip, nên mỗi bộ lọc đang dùng là một chip bỏ được
  const chips: FilterChip[] = []
  if (filters.warehouseId) {
    const warehouse = warehouses.find((item) => item.id === filters.warehouseId)
    chips.push({
      key: 'warehouse',
      label: `Kho: ${warehouse?.name ?? filters.warehouseId}`,
      onRemove: () => onChange({ warehouseId: undefined })
    })
  }
  if (filters.status)
    chips.push({
      key: 'status',
      label: `Trạng thái: ${STOCKTAKE_STATUS_META[filters.status].label}`,
      onRemove: () => onChange({ status: undefined })
    })

  return (
    <FilterBar chips={chips} onReset={onReset} resultLabel={`${total.toLocaleString('vi-VN')} phiếu`}>
      <Field label='Kho kiểm kê' htmlFor='stocktake-warehouse' className='w-full sm:w-64'>
        <Select
          id='stocktake-warehouse'
          value={filters.warehouseId ?? ''}
          onChange={(event) => onChange({ warehouseId: event.target.value ? Number(event.target.value) : undefined })}
          placeholder={isWarehouseLoading ? 'Đang tải danh sách kho…' : 'Tất cả kho'}
          options={warehouses.map((warehouse) => ({ value: warehouse.id, label: warehouseLabel(warehouse) }))}
        />
      </Field>
      <Field label='Trạng thái' htmlFor='stocktake-status' className='w-full sm:w-52'>
        <Select
          id='stocktake-status'
          value={filters.status ?? ''}
          onChange={(event) => onChange({ status: (event.target.value || undefined) as StocktakeStatus | undefined })}
          placeholder='Tất cả trạng thái'
          options={STOCKTAKE_STATUS_OPTIONS}
        />
      </Field>
    </FilterBar>
  )
}

export default StocktakeToolbar
