import type { ReactNode } from 'react'
import {
  Badge,
  Button,
  Card,
  DataTable,
  DateText,
  Icon,
  Pagination,
  StateView,
  Tag,
  type DataColumn
} from '@/shared/design-system'
import type { AdminUser } from '@/shared/types/admin-user.type'
import { ROLE_LABELS } from '@/shared/constants/role.constant'
import { ROLE_TONES, USER_STATUS_META } from '../../admin-user.constant'
import AdminUserIdentity from './components/admin-user-identity'
import AdminUserActions from './components/admin-user-actions'

interface AdminUserTableProps {
  data: AdminUser[]
  isLoading: boolean
  /** Trang hiện tại đếm từ 1 (use-admin-user-list tự trừ 1 khi gọi API) */
  page: number
  pageSize: number
  total: number
  currentUserId: number
  actorIsPrivileged: boolean
  hasFilters: boolean
  toolbar?: ReactNode
  onPageChange: (page: number, pageSize: number) => void
  onCreate: () => void
  onClearFilters: () => void
  onEdit: (user: AdminUser) => void
  onToggleLock: (user: AdminUser) => void
  onDeactivate: (user: AdminUser) => void
}

const AdminUserTable = ({
  data,
  isLoading,
  page,
  pageSize,
  total,
  currentUserId,
  actorIsPrivileged,
  hasFilters,
  toolbar,
  onPageChange,
  onCreate,
  onClearFilters,
  onEdit,
  onToggleLock,
  onDeactivate
}: AdminUserTableProps) => {
  const columns: DataColumn<AdminUser>[] = [
    {
      key: 'account',
      title: 'Tài khoản',
      render: (user) => <AdminUserIdentity user={user} isSelf={user.id === currentUserId} />
    },
    {
      key: 'phone',
      title: 'Liên hệ',
      width: 155,
      render: (user) =>
        user.phone ? (
          <span className='text-text-body inline-flex items-center gap-1.5 text-sm'>
            <Icon name='phone' size={13} className='text-text-muted' />
            <span className='sb-num'>{user.phone}</span>
          </span>
        ) : (
          <span className='text-text-muted text-xs italic'>Chưa cập nhật</span>
        )
    },
    {
      key: 'roles',
      title: 'Vai trò',
      width: 230,
      render: (user) => (
        <div className='flex flex-wrap gap-1'>
          {user.roles.map((role) => (
            <Tag key={role} tone={ROLE_TONES[role]}>
              {ROLE_LABELS[role]}
            </Tag>
          ))}
        </div>
      )
    },
    {
      key: 'status',
      title: 'Trạng thái',
      width: 160,
      render: (user) => {
        const meta = USER_STATUS_META[user.status]
        return (
          <Badge tone={meta.tone} icon={meta.icon}>
            {meta.label}
          </Badge>
        )
      }
    },
    {
      key: 'createdAt',
      title: 'Ngày tạo',
      width: 120,
      render: (user) => <DateText value={user.createdAt} className='text-text-secondary text-sm' />
    },
    {
      key: 'actions',
      title: 'Thao tác',
      width: 130,
      align: 'right',
      render: (user) => (
        <AdminUserActions
          user={user}
          currentUserId={currentUserId}
          actorIsPrivileged={actorIsPrivileged}
          onEdit={onEdit}
          onToggleLock={onToggleLock}
          onDeactivate={onDeactivate}
        />
      )
    }
  ]

  return (
    <Card
      flush
      icon='team'
      title={
        <span className='inline-flex items-center gap-2'>
          Danh sách tài khoản
          <Tag tone='info'>{total.toLocaleString('vi-VN')}</Tag>
        </span>
      }
    >
      {toolbar}

      <DataTable<AdminUser>
        layout='fit'
        rowKey='id'
        columns={columns}
        rows={data}
        loading={isLoading}
        empty={
          <StateView
            compact
            kind={hasFilters ? 'no-results' : 'empty'}
            title={hasFilters ? 'Không tìm thấy tài khoản phù hợp' : 'Chưa có tài khoản nào trong hệ thống'}
            actions={
              hasFilters ? (
                <Button size='sm' onClick={onClearFilters}>
                  Xóa bộ lọc
                </Button>
              ) : (
                <Button size='sm' variant='primary' icon='user-add' onClick={onCreate}>
                  Thêm tài khoản đầu tiên
                </Button>
              )
            }
          />
        }
      />
      <div className='border-border-subtle border-t px-[18px] py-3'>
        <Pagination
          page={page}
          pageSize={pageSize}
          total={total}
          unit='tài khoản'
          onChange={(nextPage) => onPageChange(nextPage, pageSize)}
          onPageSizeChange={(nextSize) => onPageChange(1, nextSize)}
        />
      </div>
    </Card>
  )
}

export default AdminUserTable
