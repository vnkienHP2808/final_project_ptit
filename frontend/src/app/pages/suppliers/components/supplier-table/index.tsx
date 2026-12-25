import {
  Badge,
  Button,
  DataTable,
  IconButton,
  Money,
  Pagination,
  StateView,
  Tag,
  Tooltip,
  type DataColumn
} from '@/shared/design-system'
import type { Supplier } from '@/shared/types/supplier.type'
import { PAYMENT_TERM_META, SUPPLIER_STATUS_META } from '../../supplier.util'

interface SupplierTableProps {
  data: Supplier[]
  isLoading: boolean
  canWrite: boolean
  /** Trang hiện tại, đếm từ 0 như API */
  page: number
  pageSize: number
  total: number
  /** Trang đếm từ 1 (giống Ant Design trước đây) để giữ nguyên handler của use-supplier-list */
  onPageChange: (page: number, size: number) => void
  onCreate: () => void
  onEdit: (supplier: Supplier) => void
  onHistory: (supplier: Supplier) => void
  onLock: (supplier: Supplier) => void
  onUnlock: (supplier: Supplier) => void
}

// Phần bảng và phân trang; khung Card flush cùng thanh lọc nằm ở trang cha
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
  const columns: DataColumn<Supplier>[] = [
    {
      key: 'code',
      title: 'Mã NCC',
      width: 120,
      render: (supplier) => <span className='sb-mono text-text-strong font-medium'>{supplier.code}</span>
    },
    {
      key: 'supplier',
      title: 'Nhà cung cấp',
      render: (supplier) => (
        <div className='min-w-0'>
          <div className='sb-table__primary'>{supplier.name}</div>
          <div className='sb-table__secondary'>MST: {supplier.taxCode}</div>
        </div>
      )
    },
    {
      key: 'contact',
      title: 'Liên hệ',
      width: 210,
      render: (supplier) => (
        <div className='min-w-0'>
          <div className='text-text-body'>{supplier.contactPerson}</div>
          <div className='sb-table__secondary'>
            {supplier.phone} · {supplier.email}
          </div>
        </div>
      )
    },
    {
      key: 'paymentTerm',
      title: 'Điều khoản',
      width: 120,
      render: (supplier) => (
        <Tooltip content={PAYMENT_TERM_META[supplier.paymentTerm].description}>
          <Tag>{PAYMENT_TERM_META[supplier.paymentTerm].label}</Tag>
        </Tooltip>
      )
    },
    {
      key: 'debt',
      title: 'Công nợ',
      width: 150,
      align: 'num',
      // Còn nợ thì tô đỏ đậm, hết nợ thì chữ nhạt như trước
      render: (supplier) =>
        Number(supplier.debt) > 0 ? (
          <Money value={Number(supplier.debt)} tone='negative' strong />
        ) : (
          <Money value={Number(supplier.debt)} className='text-text-muted' />
        )
    },
    {
      key: 'status',
      title: 'Trạng thái',
      width: 130,
      render: (supplier) => {
        const meta = SUPPLIER_STATUS_META[supplier.status]
        return <Badge tone={meta.tone}>{meta.label}</Badge>
      }
    },
    {
      key: 'actions',
      title: 'Thao tác',
      width: canWrite ? 130 : 80,
      align: 'right',
      render: (supplier) => (
        <div className='flex justify-end gap-0.5'>
          <IconButton icon='history' label='Lịch sử nhà cung cấp' size='sm' onClick={() => onHistory(supplier)} />
          {canWrite && (
            <>
              <IconButton icon='edit' label='Sửa nhà cung cấp' size='sm' onClick={() => onEdit(supplier)} />
              {supplier.status === 'ACTIVE' ? (
                <IconButton
                  icon='lock'
                  label='Khóa nhà cung cấp'
                  size='sm'
                  variant='danger-ghost'
                  onClick={() => onLock(supplier)}
                />
              ) : (
                <IconButton icon='unlock' label='Mở khóa nhà cung cấp' size='sm' onClick={() => onUnlock(supplier)} />
              )}
            </>
          )}
        </div>
      )
    }
  ]

  return (
    <>
      <DataTable<Supplier>
        layout='fit'
        rowKey='id'
        columns={columns}
        rows={data}
        loading={isLoading}
        empty={
          <StateView
            compact
            kind='empty'
            title='Chưa có nhà cung cấp nào phù hợp'
            actions={
              canWrite && (
                <Button size='sm' icon='plus' onClick={onCreate}>
                  Thêm nhà cung cấp đầu tiên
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
          unit='nhà cung cấp'
          onChange={(nextPage) => onPageChange(nextPage, pageSize)}
          onPageSizeChange={(nextSize) => onPageChange(1, nextSize)}
        />
      </div>
    </>
  )
}

export default SupplierTable
