import { Button, Flex, Input, Select } from 'antd'
import { SearchOutlined } from '@ant-design/icons'
import type { RoleCode } from '@/shared/types/auth.type'
import type { UserStatus } from '@/shared/types/admin-user.type'
import { ROLE_OPTIONS, USER_STATUS_OPTIONS } from '../../admin-user.constant'

interface AdminUserFiltersProps {
  searchInput: string
  status?: UserStatus
  role?: RoleCode
  hasFilters: boolean
  onSearchChange: (value: string) => void
  onStatusChange: (value?: UserStatus) => void
  onRoleChange: (value?: RoleCode) => void
  onReset: () => void
}

const ROLE_FILTER_OPTIONS = ROLE_OPTIONS.map((option) => ({ value: option.value, label: option.label }))

const AdminUserFilters = ({
  searchInput,
  status,
  role,
  hasFilters,
  onSearchChange,
  onStatusChange,
  onRoleChange,
  onReset
}: AdminUserFiltersProps) => (
  <Flex gap={8} wrap align='center'>
    <Input
      value={searchInput}
      onChange={(event) => onSearchChange(event.target.value)}
      prefix={<SearchOutlined className='text-slate-400' />}
      placeholder='Tìm theo họ tên hoặc tên đăng nhập...'
      allowClear
      className='w-full sm:max-w-[340px]'
    />
    <Select
      value={status}
      onChange={onStatusChange}
      options={USER_STATUS_OPTIONS}
      placeholder='Trạng thái'
      allowClear
      className='w-[160px]'
    />
    <Select
      value={role}
      onChange={onRoleChange}
      options={ROLE_FILTER_OPTIONS}
      placeholder='Vai trò'
      allowClear
      className='w-[190px]'
    />
    {hasFilters && (
      <Button type='link' onClick={onReset} className='!px-2'>
        Xóa bộ lọc
      </Button>
    )}
  </Flex>
)

export default AdminUserFilters
