import { Button, Card, Empty, Flex, Table, Tag, Tooltip, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { DeleteOutlined, EditOutlined, HistoryOutlined, PlusOutlined, TeamOutlined } from '@ant-design/icons'
import type { Customer } from '@/shared/types/customer.type'
import { formatNumber } from '@/shared/utils/number.util'
import { CUSTOMER_GROUP_META } from '../../customer.util'

interface CustomerTableProps {
  data: Customer[]
  isLoading: boolean
  canWrite: boolean
  page: number
  pageSize: number
  total: number
  onPageChange: (page: number, size: number) => void
  onCreate: () => void
  onEdit: (customer: Customer) => void
  onHistory: (customer: Customer) => void
  onDelete: (customer: Customer) => void
}

const CustomerTable = ({
  data,
  isLoading,
  canWrite,
  page,
  pageSize,
  total,
  onPageChange,
  onCreate,
  onEdit,
  onHistory,
  onDelete
}: CustomerTableProps) => {
  const columns: ColumnsType<Customer> = [
    {
      title: 'Mã khách',
      dataIndex: 'code',
      key: 'code',
      width: 120,
      render: (code: string) => (
        <Tag color='blue' className='!mr-0 font-medium'>
          {code}
        </Tag>
      )
    },
    {
      title: 'Khách hàng',
      key: 'customer',
      render: (_, customer) => (
        <div className='min-w-0'>
          <Typography.Text strong className='text-slate-800'>
            {customer.name}
          </Typography.Text>
          <div className='mt-0.5 line-clamp-1 max-w-[320px] text-xs text-slate-500'>
            {customer.email || customer.address || 'Chưa có email/địa chỉ'}
          </div>
        </div>
      )
    },
    {
      title: 'Điện thoại',
      dataIndex: 'phone',
      key: 'phone',
      width: 140,
      render: (phone: string | null) => phone || <span className='text-slate-400'>—</span>
    },
    {
      title: 'Nhóm',
      dataIndex: 'customerGroup',
      key: 'customerGroup',
      width: 130,
      render: (group: Customer['customerGroup']) => {
        const meta = CUSTOMER_GROUP_META[group]
        return <Tag color={meta.color}>{meta.label}</Tag>
      }
    },
    {
      title: 'Điểm tích lũy',
      dataIndex: 'point',
      key: 'point',
      width: 130,
      align: 'right',
      render: (point: number) => <span className='font-medium text-emerald-600'>{formatNumber(point)}</span>
    }
  ]

  columns.push({
    title: 'Thao tác',
    key: 'actions',
    width: canWrite ? 150 : 70,
    align: 'right',
    render: (_, customer) => (
      <Flex justify='flex-end' gap={2}>
        <Tooltip title='Lịch sử hóa đơn'>
          <Button
            type='text'
            icon={<HistoryOutlined />}
            onClick={() => onHistory(customer)}
            aria-label='Lịch sử hóa đơn'
          />
        </Tooltip>
        {canWrite && (
          <>
            <Tooltip title='Sửa khách hàng'>
              <Button
                type='text'
                icon={<EditOutlined />}
                onClick={() => onEdit(customer)}
                aria-label='Sửa khách hàng'
              />
            </Tooltip>
            <Tooltip title='Xóa khách hàng'>
              <Button
                type='text'
                danger
                icon={<DeleteOutlined />}
                onClick={() => onDelete(customer)}
                aria-label='Xóa khách hàng'
              />
            </Tooltip>
          </>
        )}
      </Flex>
    )
  })

  return (
    <Card
      className='!rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={8}>
          <TeamOutlined className='text-sky-600' />
          <span>Danh sách khách hàng</span>
          <Tag className='!mr-0' color='blue'>
            {total}
          </Tag>
        </Flex>
      }
    >
      <Table<Customer>
        rowKey='id'
        columns={columns}
        dataSource={data}
        loading={isLoading}
        scroll={{ x: 780 }}
        locale={{
          emptyText: (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description={
                <Flex vertical gap={8} align='center'>
                  <span className='text-slate-500'>Chưa có khách hàng nào phù hợp</span>
                  {canWrite && (
                    <Button type='primary' ghost icon={<PlusOutlined />} onClick={onCreate}>
                      Thêm khách hàng đầu tiên
                    </Button>
                  )}
                </Flex>
              }
            />
          )
        }}
        pagination={{
          current: page + 1,
          pageSize,
          total,
          showSizeChanger: true,
          pageSizeOptions: [10, 20, 50],
          showTotal: (count, range) => `${range[0]}–${range[1]} trong ${count} khách hàng`,
          onChange: onPageChange,
          className: '!mb-0 !mt-4'
        }}
      />
    </Card>
  )
}

export default CustomerTable
