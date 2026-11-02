import { DataTable, IconButton, Money, Pagination, StateView, type DataColumn } from '@/shared/design-system'
import type { SupplierDebtSummary } from '@/shared/types/supplier.type'

interface SupplierDebtTableProps {
  data: SupplierDebtSummary[]
  isLoading: boolean
  /** Trang hiện tại, đếm từ 0 như API */
  page: number
  pageSize: number
  total: number
  /** Trang đếm từ 1 (giống Ant Design trước đây) để giữ nguyên handler của use-supplier-debt-list */
  onPageChange: (page: number, size: number) => void
  onDetail: (supplier: SupplierDebtSummary) => void
}

// Phần bảng và phân trang; khung Card flush cùng thanh lọc nằm ở trang cha
const SupplierDebtTable = ({
  data,
  isLoading,
  page,
  pageSize,
  total,
  onPageChange,
  onDetail
}: SupplierDebtTableProps) => {
  const columns: DataColumn<SupplierDebtSummary>[] = [
    {
      key: 'code',
      title: 'Mã NCC',
      width: 120,
      render: (supplier) => <span className='sb-mono text-text-strong font-medium'>{supplier.code}</span>
    },
    {
      key: 'name',
      title: 'Nhà cung cấp',
      render: (supplier) => <div className='sb-table__primary'>{supplier.name}</div>
    },
    {
      key: 'openingBalance',
      title: 'Nợ đầu kỳ',
      width: 150,
      align: 'num',
      render: (supplier) => <Money value={Number(supplier.openingBalance)} />
    },
    {
      key: 'orderDebt',
      title: 'Nợ phiếu nhập',
      width: 150,
      align: 'num',
      render: (supplier) => <Money value={Number(supplier.orderDebt)} />
    },
    {
      key: 'overdueDebt',
      title: 'Nợ quá hạn',
      width: 150,
      align: 'num',
      render: (supplier) =>
        Number(supplier.overdueDebt) > 0 ? (
          <Money value={Number(supplier.overdueDebt)} tone='negative' strong />
        ) : (
          <Money value={Number(supplier.overdueDebt)} className='text-text-muted' />
        )
    },
    {
      key: 'totalDebt',
      title: 'Tổng nợ',
      width: 160,
      align: 'num',
      render: (supplier) => <Money value={Number(supplier.totalDebt)} tone='negative' strong />
    },
    {
      key: 'actions',
      title: 'Thao tác',
      width: 80,
      align: 'right',
      render: (supplier) => (
        <IconButton icon='eye' label='Xem chi tiết công nợ' size='sm' onClick={() => onDetail(supplier)} />
      )
    }
  ]

  return (
    <>
      <DataTable<SupplierDebtSummary>
        layout='fit'
        rowKey='id'
        columns={columns}
        rows={data}
        loading={isLoading}
        empty={<StateView compact kind='empty' title='Không có nhà cung cấp nào đang còn công nợ' />}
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

export default SupplierDebtTable
