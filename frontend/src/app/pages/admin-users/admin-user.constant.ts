import type { IconName, Tone } from '@/shared/design-system'
import { ROLE_LABELS } from '@/shared/constants/role.constant'
import type { RoleCode } from '@/shared/types/auth.type'
import type { UserStatus } from '@/shared/types/admin-user.type'

interface UserStatusMeta {
  label: string
  tone: Tone
  icon: IconName
  description: string
}

// ADMIN/OWNER được quản lý mọi tài khoản; HR_STAFF chỉ thao tác tài khoản nghiệp vụ
const PRIVILEGED_ROLES: RoleCode[] = ['ADMIN', 'OWNER']
const HR_ASSIGNABLE_ROLES: RoleCode[] = ['HR_STAFF', 'WAREHOUSE_STAFF', 'SALES_STAFF', 'ACCOUNTANT', 'TAX_REVIEWER']

const ALL_ROLES: RoleCode[] = [
  'ADMIN',
  'OWNER',
  'HR_STAFF',
  'ACCOUNTANT',
  'SALES_STAFF',
  'WAREHOUSE_STAFF',
  'TAX_REVIEWER'
]

const ROLE_DESCRIPTIONS: Record<RoleCode, string> = {
  ADMIN: 'Toàn quyền quản trị hệ thống và tài khoản',
  OWNER: 'Toàn quyền quản lý doanh nghiệp',
  HR_STAFF: 'Quản lý tài khoản và hồ sơ nhân sự',
  ACCOUNTANT: 'Nghiệp vụ kế toán, thuế và bảng lương',
  SALES_STAFF: 'Bán hàng, khách hàng và hoá đơn',
  WAREHOUSE_STAFF: 'Nhập xuất kho và quản lý hàng hoá',
  TAX_REVIEWER: 'Duyệt kho luật và câu trả lời thuế của trợ lý'
}

// Màu thẻ vai trò theo tone của design system (thay bảng màu Ant Design ROLE_COLORS)
const ROLE_TONES: Record<RoleCode, Tone> = {
  ADMIN: 'warning',
  OWNER: 'info',
  HR_STAFF: 'attention',
  ACCOUNTANT: 'ai',
  SALES_STAFF: 'success',
  WAREHOUSE_STAFF: 'neutral',
  TAX_REVIEWER: 'warning'
}

const USER_STATUSES: UserStatus[] = ['ACTIVE', 'INACTIVE', 'LOCKED']

const USER_STATUS_META: Record<UserStatus, UserStatusMeta> = {
  ACTIVE: {
    label: 'Đang hoạt động',
    tone: 'success',
    icon: 'check-circle',
    description: 'Có thể đăng nhập hệ thống'
  },
  INACTIVE: {
    label: 'Đã vô hiệu hoá',
    tone: 'neutral',
    icon: 'stop',
    description: 'Tài khoản đã bị vô hiệu hoá, có thể kích hoạt lại'
  },
  LOCKED: {
    label: 'Đã khóa',
    tone: 'danger',
    icon: 'lock',
    description: 'Không thể đăng nhập'
  }
}

const USER_STATUS_OPTIONS = USER_STATUSES.map((status) => ({
  value: status,
  label: USER_STATUS_META[status].label
}))

const ROLE_OPTIONS = ALL_ROLES.map((role) => ({
  value: role,
  label: ROLE_LABELS[role],
  tone: ROLE_TONES[role],
  description: ROLE_DESCRIPTIONS[role]
}))

export {
  PRIVILEGED_ROLES,
  HR_ASSIGNABLE_ROLES,
  ALL_ROLES,
  ROLE_DESCRIPTIONS,
  ROLE_TONES,
  ROLE_OPTIONS,
  USER_STATUSES,
  USER_STATUS_META,
  USER_STATUS_OPTIONS
}
export type { UserStatusMeta }
