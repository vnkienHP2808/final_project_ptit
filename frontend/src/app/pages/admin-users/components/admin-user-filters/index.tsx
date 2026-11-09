import { Field, FilterBar, SearchInput, Select, type FilterChip } from '@/shared/design-system'
import { ROLE_LABELS } from '@/shared/constants/role.constant'
import type { RoleCode } from '@/shared/types/auth.type'
import type { UserStatus } from '@/shared/types/admin-user.type'
import { ROLE_OPTIONS, USER_STATUS_META, USER_STATUS_OPTIONS } from '../../admin-user.constant'

interface AdminUserFiltersProps {
  searchInput: string
  status?: UserStatus
  role?: RoleCode
  hasFilters: boolean
  /** Đang xem cả tài khoản đã vô hiệu hoá (bấm thẻ "Tổng tài khoản"); cần để hiện chip và bật "Xóa lọc" */
  showInactive?: boolean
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
  showInactive = false,
  onSearchChange,
  onStatusChange,
  onRoleChange,
  onReset
}: AdminUserFiltersProps) => {
  // FilterBar chỉ bật "Xóa lọc" khi có chip, nên mỗi bộ lọc đang dùng là một chip bỏ được
  const chips: FilterChip[] = []
  if (searchInput.trim()) {
    chips.push({ key: 'search', label: `Từ khóa: ${searchInput.trim()}`, onRemove: () => onSearchChange('') })
  }
  if (status) {
    chips.push({
      key: 'status',
      label: `Trạng thái: ${USER_STATUS_META[status].label}`,
      onRemove: () => onStatusChange()
    })
  } else if (showInactive) {
    // Chọn trạng thái rỗng thì hook tắt luôn chế độ xem tài khoản đã vô hiệu hoá
    chips.push({ key: 'inactive', label: 'Gồm tài khoản đã vô hiệu hoá', onRemove: () => onStatusChange() })
  }
  if (role) {
    chips.push({ key: 'role', label: `Vai trò: ${ROLE_LABELS[role]}`, onRemove: () => onRoleChange() })
  }

  return (
    <FilterBar chips={chips} onReset={hasFilters ? onReset : undefined}>
      <Field
        label='Tìm kiếm'
        htmlFor='admin-user-search'
        className='min-w-[240px] flex-1 basis-[280px] sm:max-w-[340px]'
      >
        <SearchInput
          id='admin-user-search'
          value={searchInput}
          onChange={onSearchChange}
          placeholder='Tìm theo họ tên hoặc tên đăng nhập...'
        />
      </Field>
      <Field label='Trạng thái' htmlFor='admin-user-status' className='w-[180px]'>
        <Select
          id='admin-user-status'
          value={status ?? ''}
          onChange={(event) => onStatusChange((event.target.value || undefined) as UserStatus | undefined)}
          placeholder='Tất cả trạng thái'
          options={USER_STATUS_OPTIONS}
        />
      </Field>
      <Field label='Vai trò' htmlFor='admin-user-role' className='w-[200px]'>
        <Select
          id='admin-user-role'
          value={role ?? ''}
          onChange={(event) => onRoleChange((event.target.value || undefined) as RoleCode | undefined)}
          placeholder='Tất cả vai trò'
          options={ROLE_FILTER_OPTIONS}
        />
      </Field>
    </FilterBar>
  )
}

export default AdminUserFilters
