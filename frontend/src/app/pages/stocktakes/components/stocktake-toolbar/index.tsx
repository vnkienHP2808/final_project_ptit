import { Button, Flex, Select, Tag, Typography } from 'antd'
import { UndoOutlined } from '@ant-design/icons'
import type { Warehouse } from '@/shared/types/warehouse.type'
import type { StocktakeListFilters, StocktakeStatus } from '@/shared/types/stocktake.type'
import { STOCKTAKE_STATUS_OPTIONS } from '../../stocktake.util'

interface StocktakeToolbarProps {
  filters: StocktakeListFilters
  warehouses: Warehouse[]
  isWarehouseLoading: boolean
  total: number
  onChange: (patch: Partial<StocktakeListFilters>) => void
  onReset: () => void
}

const StocktakeToolbar = ({
  filters,
  warehouses,
  isWarehouseLoading,
  total,
  onChange,
  onReset
}: StocktakeToolbarProps) => {
  const hasFilter = Boolean(filters.warehouseId || filters.status)

  return (
    <div className='flex flex-wrap items-end justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm'>
      <Flex gap={12} wrap className='min-w-0 flex-1'>
        <div className='w-full sm:w-64'>
          <Typography.Text className='mb-1.5 block text-xs font-medium text-slate-500'>Kho kiểm kê</Typography.Text>
          <Select<number>
            allowClear
            value={filters.warehouseId}
            onChange={(value) => onChange({ warehouseId: value })}
            loading={isWarehouseLoading}
            placeholder='Tất cả kho'
            className='w-full'
            options={warehouses.map((warehouse) => ({
              value: warehouse.id,
              label: warehouse.isDefault ? `${warehouse.name} (mặc định)` : warehouse.name
            }))}
          />
        </div>

        <div className='w-full sm:w-52'>
          <Typography.Text className='mb-1.5 block text-xs font-medium text-slate-500'>Trạng thái</Typography.Text>
          <Select<StocktakeStatus>
            allowClear
            value={filters.status}
            onChange={(value) => onChange({ status: value })}
            placeholder='Tất cả trạng thái'
            className='w-full'
            options={STOCKTAKE_STATUS_OPTIONS}
          />
        </div>
      </Flex>

      <Flex align='center' gap={8}>
        <Tag className='!mr-0' color='green'>
          {total} phiếu
        </Tag>
        <Button icon={<UndoOutlined />} onClick={onReset} disabled={!hasFilter}>
          Xóa lọc
        </Button>
      </Flex>
    </div>
  )
}

export default StocktakeToolbar
