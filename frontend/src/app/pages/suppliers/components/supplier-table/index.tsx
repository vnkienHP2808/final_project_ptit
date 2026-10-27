import { Button, Card, Empty, Flex, Table, Tag, Tooltip, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import {
  EditOutlined,
  HistoryOutlined,
  LockOutlined,
  PlusOutlined,
  ShopOutlined,
  UnlockOutlined
} from '@ant-design/icons'
import type { Supplier } from '@/shared/types/supplier.type'
import { formatCurrency } from '@/shared/utils/number.util'
import { PAYMENT_TERM_META, SUPPLIER_STATUS_META } from '../../supplier.util'

interface SupplierTableProps {
  data: Supplier[]
  isLoading: boolean
  canWrite: boolean
  page: number
  pageSize: number
  total: number
  onPageChange: (page: number, size: number) => void
  onCreate: () => void
  onEdit: (supplier: Supplier) => void
  onHistory: (supplier: Supplier) => void
  onLock: (supplier: Supplier) => void
  onUnlock: (supplier: Supplier) => void
}

const SupplierTable = ({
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
  onLock,
  onUnlock
}: SupplierTableProps) => {
  const columns: ColumnsType<Supplier> = [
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
      key: 'supplier',
      render: (_, supplier) => (
        <div className='min-w-0'>
          <Typography.Text strong className='text-slate-800'>
            {supplier.name}
          </Typography.Text>
          <div className='mt-0.5 text-xs text-slate-500'>MST: {supplier.taxCode}</div>
        </div>
      )
    },
    {
      title: 'Liên hệ',
      key: 'contact',
      width: 210,
      render: (_, supplier) => (
        <div className='text-sm'>
          <div className='text-slate-700'>{supplier.contactPerson}</div>
          <div className='text-xs text-slate-500'>
            {supplier.phone} · {supplier.email}
          </div>
        </div>
      )
    },
    {
      title: 'Điều khoản',
      dataIndex: 'paymentTerm',
      key: 'paymentTerm',
      width: 120,
      render: (term: Supplier['paymentTerm']) => (
        <Tooltip title={PAYMENT_TERM_META[term].description}>
          <Tag>{PAYMENT_TERM_META[term].label}</Tag>
        </Tooltip>
      )
    },
    {
      title: 'Công nợ',
      dataIndex: 'debt',
      key: 'debt',
      width: 150,
      align: 'right',
      render: (debt: number) => (
        <span className={Number(debt) > 0 ? 'font-semibold text-rose-600' : 'text-slate-500'}>
          {formatCurrency(Number(debt))}
        </span>
      )
    },
    {
      title: 'Trạng thái',
      dataIndex: 'status',
      key: 'status',
      width: 130,
      render: (status: Supplier['status']) => {
        const meta = SUPPLIER_STATUS_META[status]
        return <Tag color={meta.color}>{meta.label}</Tag>
      }
    }
  ]

  columns.push({
    title: 'Thao tác',
    key: 'actions',
    width: canWrite ? 180 : 70,
    align: 'right',
    render: (_, supplier) => (
      <Flex justify='flex-end' gap={2}>
        <Tooltip title='Lịch sử phiếu nhập & thanh toán'>
          <Button
            type='text'
            icon={<HistoryOutlined />}
            onClick={() => onHistory(supplier)}
            aria-label='Lịch sử nhà cung cấp'
          />
        </Tooltip>
        {canWrite && (
          <>
            <Tooltip title='Sửa nhà cung cấp'>
              <Button
                type='text'
                icon={<EditOutlined />}
                onClick={() => onEdit(supplier)}
                aria-label='Sửa nhà cung cấp'
              />
            </Tooltip>
            {supplier.status === 'ACTIVE' ? (
              <Tooltip title='Khóa nhà cung cấp'>
                <Button
                  type='text'
                  danger
                  icon={<LockOutlined />}
                  onClick={() => onLock(supplier)}
                  aria-label='Khóa nhà cung cấp'
                />
              </Tooltip>
            ) : (
              <Tooltip title='Mở khóa nhà cung cấp'>
                <Button
                  type='text'
                  icon={<UnlockOutlined />}
                  onClick={() => onUnlock(supplier)}
                  aria-label='Mở khóa nhà cung cấp'
                />
              </Tooltip>
            )}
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
          <ShopOutlined className='text-emerald-600' />
          <span>Danh sách nhà cung cấp</span>
          <Tag className='!mr-0' color='green'>
            {total}
          </Tag>
        </Flex>
      }
    >
      <Table<Supplier>
        rowKey='id'
        columns={columns}
        dataSource={data}
        loading={isLoading}
        scroll={{ x: 980 }}
        locale={{
          emptyText: (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description={
                <Flex vertical gap={8} align='center'>
                  <span className='text-slate-500'>Chưa có nhà cung cấp nào phù hợp</span>
                  {canWrite && (
                    <Button type='primary' ghost icon={<PlusOutlined />} onClick={onCreate}>
                      Thêm nhà cung cấp đầu tiên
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
          showTotal: (count, range) => `${range[0]}–${range[1]} trong ${count} nhà cung cấp`,
          onChange: onPageChange,
          className: '!mb-0 !mt-4'
        }}
      />
    </Card>
  )
}

export default SupplierTable
