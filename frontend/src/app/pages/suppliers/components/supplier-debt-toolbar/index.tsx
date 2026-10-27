import { Card, Flex, Input, Tag, Typography } from 'antd'
import { SearchOutlined } from '@ant-design/icons'

interface SupplierDebtToolbarProps {
  search: string
  total: number
  onSearchChange: (value: string) => void
}

const SupplierDebtToolbar = ({ search, total, onSearchChange }: SupplierDebtToolbarProps) => (
  <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 16 } }}>
    <Flex align='center' justify='space-between' gap={12} wrap>
      <Input.Search
        value={search}
        onChange={(event) => onSearchChange(event.target.value)}
        placeholder='Tìm nhà cung cấp đang có công nợ...'
        allowClear
        prefix={<SearchOutlined className='text-slate-400' />}
        className='max-w-[340px]'
      />
      <Typography.Text className='text-sm text-slate-500'>
        Đang có{' '}
        <Tag className='!mr-0' color='red'>
          {total}
        </Tag>{' '}
        nhà cung cấp còn nợ
      </Typography.Text>
    </Flex>
  </Card>
)

export default SupplierDebtToolbar
