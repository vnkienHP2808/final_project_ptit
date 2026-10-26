import { Card, Flex, Input, Select, Tag, Typography } from 'antd'
import { FilterOutlined, SearchOutlined } from '@ant-design/icons'
import type { SupplierStatus } from '@/shared/types/supplier.type'
import { SUPPLIER_STATUS_META } from '../../supplier.util'

interface SupplierToolbarProps {
  search: string
  status?: SupplierStatus
  total: number
  onSearchChange: (value: string) => void
  onStatusChange: (value?: SupplierStatus) => void
}

const SupplierToolbar = ({ search, status, total, onSearchChange, onStatusChange }: SupplierToolbarProps) => (
  <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 16 } }}>
    <Flex align='center' justify='space-between' gap={12} wrap>
      <Flex align='center' gap={10} wrap className='min-w-0 flex-1'>
        <Input.Search
          value={search}
          onChange={(event) => onSearchChange(event.target.value)}
          placeholder='Tìm theo tên, mã, mã số thuế...'
          allowClear
          prefix={<SearchOutlined className='text-slate-400' />}
          className='max-w-[340px]'
        />
        <Select<SupplierStatus>
          value={status}
          onChange={onStatusChange}
          placeholder={
            <Flex align='center' gap={6}>
              <FilterOutlined />
              <span>Trạng thái</span>
            </Flex>
          }
          allowClear
          className='min-w-[170px]'
          options={(Object.keys(SUPPLIER_STATUS_META) as SupplierStatus[]).map((value) => ({
            value,
            label: SUPPLIER_STATUS_META[value].label
          }))}
        />
      </Flex>

      <Typography.Text className='text-sm text-slate-500'>
        Tổng cộng <Tag className='!mr-0'>{total}</Tag> nhà cung cấp
      </Typography.Text>
    </Flex>
  </Card>
)

export default SupplierToolbar
