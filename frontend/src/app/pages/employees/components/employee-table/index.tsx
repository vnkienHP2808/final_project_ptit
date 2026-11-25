import {
  Avatar,
  Button,
  DataTable,
  DateText,
  Icon,
  IconButton,
  Money,
  Pagination,
  StateView,
  Tag,
  type DataColumn
} from '@/shared/design-system'
import type { Employee } from '@/shared/types/employee.type'
import { CONTRACT_TYPE_META } from '../../employee.util'

interface EmployeeTableProps {
  data: Employee[]
  isLoading: boolean
  /** Trang hiện tại, đếm từ 0 như API */
  page: number
  pageSize: number
  total: number
  /** Trang đếm từ 1 */
  onPageChange: (page: number, size: number) => void
  onEdit: (employee: Employee) => void
  onLink: (employee: Employee) => void
  onUnlink: (employee: Employee) => void
  onDelete: (employee: Employee) => void
}

// Phần bảng và phân trang; khung Card flush cùng thanh lọc nằm ở trang cha
const EmployeeTable = ({
  data,
  isLoading,
  page,
  pageSize,
  total,
  onPageChange,
  onEdit,
  onLink,
  onUnlink,
  onDelete
}: EmployeeTableProps) => {
  const columns: DataColumn<Employee>[] = [
    {
      key: 'employee',
      title: 'Nhân viên',
      width: 240,
      render: (employee) => (
        <div className='flex items-center gap-2.5'>
          <Avatar name={employee.fullName} src={employee.photoUrl ?? undefined} />
          <div className='min-w-0'>
            <div className='sb-table__primary truncate'>{employee.fullName}</div>
            <div className='sb-table__secondary truncate'>{employee.email ?? 'Chưa có email'}</div>
          </div>
        </div>
      )
    },
    {
      key: 'code',
      title: 'Mã NV',
      width: 100,
      render: (employee) => <span className='sb-mono'>{employee.code}</span>
    },
    {
      key: 'department',
      title: 'Phòng ban / Chức vụ',
      width: 160,
      render: (employee) => (
        <div>
          <div className='text-text-body'>{employee.department ?? '—'}</div>
          <div className='text-text-muted text-xs'>{employee.position ?? 'Chưa cập nhật'}</div>
        </div>
      )
    },
    {
      key: 'contractType',
      title: 'Loại HĐ',
      width: 140,
      render: (employee) => {
        const meta = CONTRACT_TYPE_META[employee.contractType]
        return <Tag tone={meta.tone}>{meta.label}</Tag>
      }
    },
    {
      key: 'contract',
      title: 'Hợp đồng',
      width: 110,
      render: (employee) =>
        employee.urlContract ? (
          <a
            href={employee.urlContract}
            target='_blank'
            rel='noreferrer'
            download
            className='text-text-link inline-flex items-center gap-1 hover:underline'
          >
            <Icon name='file-text' size={13} /> Xem / tải
          </a>
        ) : (
          <span className='text-text-muted text-xs'>Chưa tải lên</span>
        )
    },
    {
      key: 'account',
      title: 'Tài khoản',
      width: 150,
      render: (employee) =>
        employee.userId ? (
          <div>
            <Tag tone='success'>Đã liên kết</Tag>
            <div className='text-text-muted mt-1 text-xs'>{employee.accountUsername ?? employee.code}</div>
          </div>
        ) : (
          <div>
            <Tag>Chưa liên kết</Tag>
            <div>
              {/* Chưa có email thì mở form sửa để bổ sung, như bản cũ */}
              <Button
                variant='link'
                size='sm'
                className='mt-1 !h-auto !p-0 text-left text-xs !whitespace-normal'
                onClick={() => (employee.email ? onLink(employee) : onEdit(employee))}
              >
                {employee.email ? 'Liên kết tài khoản' : 'Bổ sung email'}
              </Button>
            </div>
          </div>
        )
    },
    {
      key: 'startDate',
      title: 'Ngày bắt đầu',
      width: 150,
      render: (employee) => <DateText value={employee.startDate} />
    },
    {
      key: 'baseSalary',
      title: 'Lương cơ bản',
      width: 190,
      align: 'num',
      render: (employee) => <Money value={employee.baseSalary} strong />
    },
    {
      key: 'actions',
      title: 'Thao tác',
      width: 180,
      align: 'right',
      sticky: 'right',
      render: (employee) => (
        <div className='flex justify-end gap-0.5'>
          <IconButton icon='edit' label='Sửa thông tin' size='sm' onClick={() => onEdit(employee)} />
          {employee.userId && (
            <IconButton
              icon='disconnect'
              label='Gỡ liên kết tài khoản'
              size='sm'
              variant='danger-ghost'
              onClick={() => onUnlink(employee)}
            />
          )}
          <IconButton
            icon='delete'
            label='Xóa nhân viên'
            size='sm'
            variant='danger-ghost'
            onClick={() => onDelete(employee)}
          />
        </div>
      )
    }
  ]

  return (
    <>
      <DataTable<Employee>
        layout='fit'
        rowKey='id'
        columns={columns}
        rows={data}
        loading={isLoading}
        empty={<StateView compact kind='empty' title='Chưa có nhân viên nào' />}
      />
      <div className='border-border-subtle border-t px-[18px] py-3'>
        <Pagination
          page={page + 1}
          pageSize={pageSize}
          total={total}
          unit='nhân viên'
          onChange={(nextPage) => onPageChange(nextPage, pageSize)}
          onPageSizeChange={(nextSize) => onPageChange(1, nextSize)}
        />
      </div>
    </>
  )
}

export default EmployeeTable
