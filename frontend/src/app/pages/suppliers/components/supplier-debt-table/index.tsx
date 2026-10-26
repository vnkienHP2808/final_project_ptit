import { Button, Card, Empty, Flex, Table, Tag, Tooltip, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { EyeOutlined, WalletOutlined } from '@ant-design/icons'
import type { SupplierDebtSummary } from '@/shared/types/supplier.type'
import { formatCurrency } from '@/shared/utils/number.util'

interface SupplierDebtTableProps {
  data: SupplierDebtSummary[]
  isLoading: boolean
  page: number
  pageSize: number
  total: number
  onPageChange: (page: number, size: number) => void
  onDetail: (supplier: SupplierDebtSummary) => void
}

const SupplierDebtTable = ({
  data,
  isLoading,
  page,
  pageSize,
  total,
  onPageChange,
  onDetail
}: SupplierDebtTableProps) => {
  const columns: ColumnsType<SupplierDebtSummary> = [
    {
      title: 'Mã NCC',
      dataIndex: 'code',
      key: 'code',
      width: 120,
      render: (code: string) => (
        <Tag color='green' className='!mr-0 font-medium'>
          {code}
        </Tag>
      )
    },
    {
      title: 'Nhà cung cấp',
      dataIndex: 'name',
      key: 'name',
      render: (name: string) => (
        <Typography.Text strong className='text-slate-800'>
          {name}
        </Typography.Text>
      )
    },
    {
      title: 'Nợ đầu kỳ',
      dataIndex: 'openingBalance',
      key: 'openingBalance',
      width: 150,
      align: 'right',
      render: (amount: number) => formatCurrency(Number(amount))
    },
    {
      title: 'Nợ phiếu nhập',
      dataIndex: 'orderDebt',
      key: 'orderDebt',
      width: 150,
      align: 'right',
      render: (amount: number) => formatCurrency(Number(amount))
    },
    {
      title: 'Nợ quá hạn',
      dataIndex: 'overdueDebt',
      key: 'overdueDebt',
      width: 150,
      align: 'right',
      render: (amount: number) => (
        <span className={Number(amount) > 0 ? 'font-semibold text-rose-600' : 'text-slate-400'}>
          {formatCurrency(Number(amount))}
        </span>
      )
    },
    {
      title: 'Tổng nợ',
      dataIndex: 'totalDebt',
      key: 'totalDebt',
      width: 160,
      align: 'right',
      render: (amount: number) => (
        <span className='text-base font-semibold text-rose-600'>{formatCurrency(Number(amount))}</span>
      )
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: 90,
      align: 'right',
      render: (_, supplier) => (
        <Tooltip title='Xem chi tiết công nợ'>
          <Button
            type='text'
            icon={<EyeOutlined />}
            onClick={() => onDetail(supplier)}
            aria-label='Xem chi tiết công nợ'
          />
        </Tooltip>
      )
    }
  ]

  return (
    <Card
      className='!rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={8}>
          <WalletOutlined className='text-rose-500' />
          <span>Công nợ phải trả</span>
          <Tag className='!mr-0' color='red'>
            {total}
          </Tag>
        </Flex>
      }
    >
      <Table<SupplierDebtSummary>
        rowKey='id'
        columns={columns}
        dataSource={data}
        loading={isLoading}
        scroll={{ x: 1000 }}
        locale={{
          emptyText: (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description={<span className='text-slate-500'>Không có nhà cung cấp nào đang còn công nợ</span>}
            />
          )
        }}
        pagination={{
          current: page + 1,
          pageSize,
          total,
          showSizeChanger: true,
          pageSizeOptions: [10, 20, 50],
          showTotal: (count, range) => `${range[0]}–${range[1]} trong ${count} nhà cung cấp`,
          onChange: onPageChange,
          className: '!mb-0 !mt-4'
        }}
      />
    </Card>
  )
}

export default SupplierDebtTable
