import {
  Avatar,
  Button,
  DataTable,
  Pagination,
  StateView,
  StatusBadge,
  Tag,
  Tooltip,
  type DataColumn
} from '@/shared/design-system'
import type { LeaveRequest } from '@/shared/types/leave-request.type'
import { LEAVE_TYPE_META, STATUS_META, countDays, formatDate } from '../../leave-request.util'

interface LeaveRequestTableProps {
  data: LeaveRequest[]
  isLoading: boolean
  /** Trang hiện tại, đếm từ 0 như API */
  page: number
  pageSize: number
  total: number
  /** Trang đếm từ 0 */
  onPageChange: (page: number) => void
  onPageSizeChange: (size: number) => void
  onOpenDetail: (request: LeaveRequest) => void
}

const LeaveRequestTable = ({
  data,
  isLoading,
  page,
  pageSize,
  total,
  onPageChange,
  onPageSizeChange,
  onOpenDetail
}: LeaveRequestTableProps) => {
  const columns: DataColumn<LeaveRequest>[] = [
    {
      key: 'employee',
      title: 'Nhân viên',
      width: 240,
      render: (record) => (
        <div className='flex items-center gap-2.5'>
          <Avatar name={record.employee.fullName} />
          <div className='min-w-0'>
            <div className='sb-table__primary'>{record.employee.fullName}</div>
            <div className='sb-table__secondary sb-mono'>{record.employee.code}</div>
          </div>
        </div>
      )
    },
    {
      key: 'leaveType',
      title: 'Loại nghỉ',
      width: 130,
      render: (record) => {
        const meta = LEAVE_TYPE_META[record.leaveType]
        return <Tag tone={meta.tone}>{meta.label}</Tag>
      }
    },
    {
      key: 'period',
      title: 'Thời gian',
      width: 210,
      render: (record) => (
        <div>
          <div className='sb-num text-text-body'>
            {formatDate(record.startDate)} → {formatDate(record.endDate)}
          </div>
          <div className='text-text-muted text-xs'>{countDays(record.startDate, record.endDate)} ngày</div>
        </div>
      )
    },
    {
      key: 'reason',
      title: 'Lý do',
      width: 260,
      render: (record) => (
        <Tooltip content={record.reason}>
          <span className='text-text-secondary line-clamp-1 max-w-[280px]'>{record.reason}</span>
        </Tooltip>
      )
    },
    {
      key: 'status',
      title: 'Trạng thái',
      width: 130,
      render: (record) => <StatusBadge kind='leave' status={record.status} label={STATUS_META[record.status].label} />
    },
    {
      key: 'actions',
      title: 'Thao tác',
      width: 120,
      align: 'right',
      render: (record) => (
        <Button
          size='sm'
          icon='eye'
          onClick={(event) => {
            // Bấm dòng cũng mở chi tiết: chặn nổi bọt để không gọi API chi tiết hai lần
            event.stopPropagation()
            onOpenDetail(record)
          }}
        >
          Chi tiết
        </Button>
      )
    }
  ]

  return (
    <>
      <DataTable<LeaveRequest>
        layout='fit'
        rowKey='id'
        columns={columns}
        rows={data}
        loading={isLoading}
        onRowClick={onOpenDetail}
        chevron={false}
        empty={<StateView compact kind='empty' title='Chưa có đơn nghỉ phép' />}
      />
      <div className='border-border-subtle border-t px-[18px] py-3'>
        <Pagination
          page={page + 1}
          pageSize={pageSize}
          total={total}
          unit='đơn'
          onChange={(nextPage) => onPageChange(nextPage - 1)}
          onPageSizeChange={onPageSizeChange}
        />
      </div>
    </>
  )
}

export default LeaveRequestTable
