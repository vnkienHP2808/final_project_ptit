import type { ReactNode } from 'react'
import { Button, Card, Empty, Flex, Table, Tag } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import {
  CheckCircleOutlined,
  LockOutlined,
  PhoneOutlined,
  StopOutlined,
  TeamOutlined,
  UserAddOutlined
} from '@ant-design/icons'
import type { AdminUser, UserStatus } from '@/shared/types/admin-user.type'
import { ROLE_COLORS, ROLE_LABELS } from '@/shared/constants/role.constant'
import { USER_STATUS_META } from '../../admin-user.constant'
import { formatUserDate } from '../../admin-user.util'
import AdminUserIdentity from './components/admin-user-identity'
import AdminUserActions from './components/admin-user-actions'

interface AdminUserTableProps {
  data: AdminUser[]
  isLoading: boolean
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

const STATUS_ICONS: Record<UserStatus, ReactNode> = {
  ACTIVE: <CheckCircleOutlined />,
  INACTIVE: <StopOutlined />,
  LOCKED: <LockOutlined />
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
  const columns: ColumnsType<AdminUser> = [
    {
      title: 'Tài khoản',
      key: 'account',
      render: (_, user) => <AdminUserIdentity user={user} isSelf={user.id === currentUserId} />
    },
    {
      title: 'Liên hệ',
      key: 'phone',
      width: 155,
      render: (_, user) =>
        user.phone ? (
          <Flex align='center' gap={6} className='text-sm text-slate-600'>
            <PhoneOutlined className='text-slate-400' />
            {user.phone}
          </Flex>
        ) : (
          <span className='text-xs text-slate-400 italic'>Chưa cập nhật</span>
        )
    },
    {
      title: 'Vai trò',
      key: 'roles',
      width: 230,
      render: (_, user) => (
        <Flex gap={4} wrap>
          {user.roles.map((role) => (
            <Tag key={role} color={ROLE_COLORS[role]} className='!mr-0'>
              {ROLE_LABELS[role]}
            </Tag>
          ))}
        </Flex>
      )
    },
    {
      title: 'Trạng thái',
      key: 'status',
      width: 160,
      render: (_, user) => {
        const meta = USER_STATUS_META[user.status]
        return (
          <Tag color={meta.color} icon={STATUS_ICONS[user.status]} className='!mr-0'>
            {meta.label}
          </Tag>
        )
      }
    },
    {
      title: 'Ngày tạo',
      key: 'createdAt',
      width: 120,
      render: (_, user) => <span className='text-sm text-slate-500'>{formatUserDate(user.createdAt)}</span>
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: 150,
      align: 'right',
      render: (_, user) => (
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
      className='!rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={8}>
          <TeamOutlined className='text-blue-600' />
          <span>Danh sách tài khoản</span>
          <Tag className='!mr-0' color='blue'>
            {total}
          </Tag>
        </Flex>
      }
    >
      {toolbar && <div className='mb-4'>{toolbar}</div>}

      <Table<AdminUser>
        rowKey='id'
        columns={columns}
        dataSource={data}
        loading={isLoading}
        scroll={{ x: 1120 }}
        rowClassName={(user) => (user.id === currentUserId ? 'bg-blue-50/40' : '')}
        locale={{
          emptyText: (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description={
                <Flex vertical gap={10} align='center'>
                  <span className='text-slate-500'>
                    {hasFilters ? 'Không tìm thấy tài khoản phù hợp' : 'Chưa có tài khoản nào trong hệ thống'}
                  </span>
                  {hasFilters ? (
                    <Button onClick={onClearFilters}>Xóa bộ lọc</Button>
                  ) : (
                    <Button type='primary' icon={<UserAddOutlined />} onClick={onCreate}>
                      Thêm tài khoản đầu tiên
                    </Button>
                  )}
                </Flex>
              }
            />
          )
        }}
        pagination={{
          current: page,
          pageSize,
          total,
          showSizeChanger: true,
          pageSizeOptions: [10, 20, 50],
          showTotal: (count, range) => `${range[0]}–${range[1]} trong ${count} tài khoản`,
          onChange: onPageChange,
          className: '!mt-4 !mb-0'
        }}
      />
    </Card>
  )
}

export default AdminUserTable
