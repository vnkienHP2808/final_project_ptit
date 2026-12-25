import { useState } from 'react'
import {
  Button,
  Card,
  DataTable,
  Dialog,
  IconButton,
  Money,
  Pagination,
  StateView,
  Tag,
  Tooltip,
  type DataColumn
} from '@/shared/design-system'
import type { PayrollRow } from '@/shared/types/payroll.type'
import { formatNumber } from '@/shared/utils/number.util'
import PayrollDetail from '../payroll-detail'
import { PAYROLL_STATUS_META, getPayrollDeductions, isRowEditable } from '../../payroll.util'

interface PayrollTableProps {
  data: PayrollRow[]
  isLoading: boolean
  onEdit: (row: PayrollRow) => void
}

const PAGE_SIZE_OPTIONS = [10, 20, 50]

interface SummaryFigureProps {
  label: string
  value: number
  tone?: 'none' | 'positive' | 'negative'
}

const SummaryFigure = ({ label, value, tone = 'none' }: SummaryFigureProps) => (
  <div className='flex min-w-0 flex-col gap-1'>
    <span className='text-text-muted text-xs font-normal'>{label}</span>
    <Money value={value} tone={tone} strong className='text-lg' />
  </div>
)

const PayrollTable = ({ data, isLoading, onEdit }: PayrollTableProps) => {
  // Bảng lương trả cả tháng một lần nên phân trang tại chỗ như Table cũ (10 dòng, đổi được 10/20/50)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(PAGE_SIZE_OPTIONS[0])
  const [detailRow, setDetailRow] = useState<PayrollRow | null>(null)

  const pageCount = Math.max(1, Math.ceil(data.length / pageSize))
  const currentPage = Math.min(page, pageCount)
  const pageRows = data.slice((currentPage - 1) * pageSize, currentPage * pageSize)

  const totalIncome = data.reduce((sum, row) => sum + Number(row.totalIncome), 0)
  const totalDeductions = data.reduce((sum, row) => sum + getPayrollDeductions(row).total, 0)
  const totalNet = data.reduce((sum, row) => sum + Number(row.netSalary), 0)

  const moneyColumn = (key: keyof PayrollRow, title: string, width: number): DataColumn<PayrollRow> => ({
    key,
    title,
    width,
    align: 'num',
    render: (row) => <Money value={Number(row[key])} className='text-text-secondary' />
  })

  const deductionColumn = (key: keyof PayrollRow, title: string): DataColumn<PayrollRow> => ({
    key,
    title,
    width: 130,
    align: 'num',
    render: (row) => <Money value={-Number(row[key])} tone='negative' />
  })

  const columns: DataColumn<PayrollRow>[] = [
    {
      key: 'employee',
      title: 'Nhân viên',
      width: 220,
      render: (row) => (
        <div className='min-w-0'>
          <div className='sb-table__primary truncate'>{row.fullName}</div>
          <div className='sb-table__secondary sb-mono'>{row.employeeCode}</div>
        </div>
      )
    },
    {
      key: 'totalIncome',
      title: 'Tổng thu nhập',
      width: 150,
      align: 'num',
      render: (row) => <Money value={Number(row.totalIncome)} className='text-text-body font-medium' />
    },
    {
      key: 'totalDeduction',
      title: 'Tổng khấu trừ',
      width: 150,
      align: 'num',
      render: (row) => <Money value={-getPayrollDeductions(row).total} tone='negative' strong />
    },
    {
      key: 'netSalary',
      title: 'Thực nhận',
      width: 150,
      align: 'num',
      render: (row) => <Money value={Number(row.netSalary)} tone='positive' strong />
    },
    moneyColumn('baseSalary', 'Lương cơ bản', 130),
    {
      key: 'workDays',
      title: 'Công',
      width: 100,
      align: 'center',
      render: (row) => (
        <span className='sb-num text-text-secondary'>
          {formatNumber(Number(row.workDays))}/{row.standardDays}
        </span>
      )
    },
    moneyColumn('attendanceSalary', 'Lương theo công', 140),
    {
      key: 'ot',
      title: 'Làm thêm',
      width: 150,
      align: 'num',
      render: (row) => (
        <div>
          <Money value={Number(row.otAmount)} className='text-text-body' />
          <div className='text-text-muted text-xs'>{formatNumber(Number(row.otHours))} giờ</div>
        </div>
      )
    },
    moneyColumn('allowance', 'Phụ cấp', 120),
    moneyColumn('bonus', 'Thưởng', 120),
    // Table cũ gom bốn cột khấu trừ dưới một tiêu đề nhóm "Khấu trừ"; DataTable không có tiêu đề nhóm
    deductionColumn('insuranceDeduction', 'Bảo hiểm'),
    deductionColumn('pitAmount', 'Thuế TNCN'),
    deductionColumn('otherDeduction', 'Khấu trừ khác'),
    {
      key: 'status',
      title: 'Trạng thái',
      width: 130,
      render: (row) => <Tag tone={PAYROLL_STATUS_META[row.status].tone}>{PAYROLL_STATUS_META[row.status].label}</Tag>
    },
    {
      key: 'actions',
      // Bảng nhiều cột phải cuộn ngang: giữ nút thao tác luôn nhìn thấy
      sticky: 'right',
      title: 'Thao tác',
      width: 100,
      align: 'right',
      render: (row) => (
        <div className='flex justify-end gap-0.5'>
          <IconButton icon='eye' label='Xem chi tiết thu nhập và khấu trừ' onClick={() => setDetailRow(row)} />
          {/* Dòng đã duyệt hoặc đã chi bị khóa: giữ nút nhưng tắt, tooltip giữ câu cũ */}
          <Tooltip
            content={isRowEditable(row) ? 'Sửa phụ cấp, thưởng, khấu trừ' : 'Bảng lương đã khóa, không sửa được'}
          >
            <IconButton
              icon='edit'
              label='Sửa dòng lương'
              tooltip={false}
              disabled={!isRowEditable(row)}
              onClick={() => onEdit(row)}
            />
          </Tooltip>
        </div>
      )
    }
  ]

  return (
    <Card
      flush
      icon='calculator'
      title={
        <span className='inline-flex items-center gap-2'>
          Chi tiết bảng lương
          <Tag tone='info'>{data.length}</Tag>
        </span>
      }
      actions={
        <span className='text-text-muted hidden text-xs sm:inline'>Thực nhận = Tổng thu nhập − Tổng khấu trừ</span>
      }
    >
      {!isLoading && data.length > 0 && (
        <section
          aria-label='Tổng cộng bảng lương'
          className='border-border-subtle bg-surface-subtle border-b px-[18px] py-4'
        >
          <p className='text-text-secondary mb-3 text-xs'>Tổng cộng · {data.length} nhân viên</p>
          <div className='grid grid-cols-1 gap-4 sm:grid-cols-3'>
            <SummaryFigure label='Tổng thu nhập' value={totalIncome} />
            <SummaryFigure label='Tổng khấu trừ' value={-totalDeductions} tone='negative' />
            <SummaryFigure label='Thực nhận' value={totalNet} tone='positive' />
          </div>
        </section>
      )}
      {data.length === 0 ? (
        <StateView
          compact
          kind={isLoading ? 'loading' : 'empty'}
          title={isLoading ? 'Đang tải bảng lương…' : 'Chưa có bảng lương cho tháng này'}
          description={
            isLoading
              ? undefined
              : 'Bấm “Tính lương” để tổng hợp công, làm thêm, bảo hiểm và thuế từ dữ liệu chấm công.'
          }
        />
      ) : (
        <DataTable<PayrollRow> rowKey='id' columns={columns} rows={pageRows} loading={isLoading} />
      )}

      {data.length > 0 && (
        <div className='border-border-subtle border-t px-[18px] py-3'>
          <Pagination
            page={currentPage}
            pageSize={pageSize}
            total={data.length}
            unit='nhân viên'
            onChange={setPage}
            onPageSizeChange={(size) => {
              setPageSize(size)
              setPage(1)
            }}
            pageSizeOptions={PAGE_SIZE_OPTIONS}
          />
        </div>
      )}

      <Dialog
        open={Boolean(detailRow)}
        size='lg'
        icon='calculator'
        title={`Chi tiết lương · ${detailRow?.fullName ?? ''}`}
        description={detailRow ? `${detailRow.employeeCode} · Thu nhập, khấu trừ và cách tính thuế TNCN` : undefined}
        onClose={() => setDetailRow(null)}
        footer={
          <Button variant='secondary' onClick={() => setDetailRow(null)}>
            Đóng
          </Button>
        }
      >
        {detailRow && <PayrollDetail row={detailRow} />}
      </Dialog>
    </Card>
  )
}

export default PayrollTable
