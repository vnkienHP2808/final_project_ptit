import { Button, Card, Flex, Input, Select, Tag, Typography } from 'antd'
import { ClearOutlined, FilterOutlined, SearchOutlined } from '@ant-design/icons'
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

const CustomerToolbar = ({ search, group, total, onSearchChange, onGroupChange, onReset }: CustomerToolbarProps) => {
  const hasFilter = Boolean(search.trim() || group)

  return (
    <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 16 } }}>
      <Flex align='center' justify='space-between' gap={12} wrap>
        <Flex align='center' gap={10} wrap className='min-w-0 flex-1'>
          <Input.Search
            value={search}
            onChange={(event) => onSearchChange(event.target.value)}
            placeholder='Tìm theo tên, mã, số điện thoại, email...'
            allowClear
            prefix={<SearchOutlined className='text-slate-400' />}
            className='max-w-[360px]'
          />
          <Select<CustomerGroup>
            value={group}
            onChange={onGroupChange}
            placeholder={
              <Flex align='center' gap={6}>
                <FilterOutlined />
                <span>Nhóm khách</span>
              </Flex>
            }
            allowClear
            className='min-w-[170px]'
            options={(Object.keys(CUSTOMER_GROUP_META) as CustomerGroup[]).map((value) => ({
              value,
              label: CUSTOMER_GROUP_META[value].label
            }))}
          />
          <Button icon={<ClearOutlined />} onClick={onReset} disabled={!hasFilter}>
            Xóa lọc
          </Button>
        </Flex>

        <Typography.Text className='text-sm text-slate-500'>
          Tổng cộng <Tag className='!mr-0'>{total}</Tag> khách hàng
        </Typography.Text>
      </Flex>
    </Card>
  )
}

export default CustomerToolbar
