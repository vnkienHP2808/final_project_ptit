import { Button, Card, DatePicker, Flex, Tag, Typography } from 'antd'
import { ClearOutlined } from '@ant-design/icons'
import dayjs from 'dayjs'
import SupplierSelect from '../supplier-select'

interface PurchaseOrderToolbarProps {
  supplierId?: number
  date?: string
  total: number
  onSupplierChange: (value?: number) => void
  onDateChange: (value?: string) => void
  onReset: () => void
}

const PurchaseOrderToolbar = ({
  supplierId,
  date,
  total,
  onSupplierChange,
  onDateChange,
  onReset
}: PurchaseOrderToolbarProps) => {
  const hasFilter = Boolean(supplierId || date)

  return (
    <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 16 } }}>
      <Flex align='center' justify='space-between' gap={12} wrap>
        <Flex align='center' gap={10} wrap className='min-w-0 flex-1'>
          <SupplierSelect
            value={supplierId}
            onChange={onSupplierChange}
            placeholder='Lọc theo nhà cung cấp'
            allowClear
            className='min-w-[240px]'
          />
          <DatePicker
            value={date ? dayjs(date) : null}
            onChange={(value) => onDateChange(value ? value.format('YYYY-MM-DD') : undefined)}
            placeholder='Lọc theo ngày nhập'
            format='DD/MM/YYYY'
            className='w-[190px]'
          />
          <Button icon={<ClearOutlined />} onClick={onReset} disabled={!hasFilter}>
            Xóa lọc
          </Button>
        </Flex>

        <Typography.Text className='text-sm text-slate-500'>
          Tổng cộng <Tag className='!mr-0'>{total}</Tag> phiếu nhập
        </Typography.Text>
      </Flex>
    </Card>
  )
}

export default PurchaseOrderToolbar
