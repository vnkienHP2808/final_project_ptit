import { Button, DataTable, IconButton, Pagination, StateView, Tag, type DataColumn } from '@/shared/design-system'
import type { Customer } from '@/shared/types/customer.type'
import { formatNumber } from '@/shared/utils/number.util'
import { CUSTOMER_GROUP_META } from '../../customer.util'

interface CustomerTableProps {
  data: Customer[]
  isLoading: boolean
  canWrite: boolean
  /** Trang hiện tại, đếm từ 0 như API */
  page: number
  pageSize: number
  total: number
  /** Trang đếm từ 1 (giống Ant Design trước đây) để giữ nguyên handler của use-customer-list */
  onPageChange: (page: number, size: number) => void
  onCreate: () => void
  onEdit: (customer: Customer) => void
  onHistory: (customer: Customer) => void
  onDelete: (customer: Customer) => void
}

// Phần bảng và phân trang; khung Card flush cùng thanh lọc nằm ở trang cha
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
  const columns: DataColumn<Customer>[] = [
    {
      key: 'code',
      title: 'Mã khách',
      width: 120,
      render: (customer) => <span className='sb-mono text-text-strong font-medium'>{customer.code}</span>
    },
    {
      key: 'customer',
      title: 'Khách hàng',
      render: (customer) => (
        <div className='min-w-0'>
          <div className='sb-table__primary'>{customer.name}</div>
          <div className='sb-table__secondary line-clamp-1 max-w-[320px]'>
            {customer.email || customer.address || 'Chưa có email/địa chỉ'}
          </div>
        </div>
      )
    },
    {
      key: 'phone',
      title: 'Điện thoại',
      width: 140,
      render: (customer) =>
        customer.phone ? <span className='sb-num'>{customer.phone}</span> : <span className='text-text-muted'>—</span>
    },
    {
      key: 'customerGroup',
      title: 'Nhóm',
      width: 130,
      render: (customer) => {
        const meta = CUSTOMER_GROUP_META[customer.customerGroup]
        return <Tag tone={meta.tone}>{meta.label}</Tag>
      }
    },
    {
      key: 'point',
      title: 'Điểm tích lũy',
      width: 130,
      align: 'num',
      render: (customer) => <span className='font-medium'>{formatNumber(customer.point)}</span>
    },
    {
      key: 'actions',
      title: 'Thao tác',
      width: canWrite ? 130 : 80,
      align: 'right',
      render: (customer) => (
        <div className='flex justify-end gap-0.5'>
          <IconButton icon='history' label='Lịch sử hóa đơn' size='sm' onClick={() => onHistory(customer)} />
          {canWrite && (
            <>
              <IconButton icon='edit' label='Sửa khách hàng' size='sm' onClick={() => onEdit(customer)} />
              <IconButton
                icon='delete'
                label='Xóa khách hàng'
                size='sm'
                variant='danger-ghost'
                onClick={() => onDelete(customer)}
              />
            </>
          )}
        </div>
      )
    }
  ]

  return (
    <>
      <DataTable<Customer>
        layout='fit'
        rowKey='id'
        columns={columns}
        rows={data}
        loading={isLoading}
        empty={
          <StateView
            compact
            kind='empty'
            title='Chưa có khách hàng nào phù hợp'
            actions={
              canWrite && (
                <Button size='sm' icon='plus' onClick={onCreate}>
                  Thêm khách hàng đầu tiên
                </Button>
              )
            }
          />
        }
      />
      <div className='border-border-subtle border-t px-[18px] py-3'>
        <Pagination
          page={page + 1}
          pageSize={pageSize}
          total={total}
          unit='khách hàng'
          onChange={(nextPage) => onPageChange(nextPage, pageSize)}
          onPageSizeChange={(nextSize) => onPageChange(1, nextSize)}
        />
      </div>
    </>
  )
}

export default CustomerTable
