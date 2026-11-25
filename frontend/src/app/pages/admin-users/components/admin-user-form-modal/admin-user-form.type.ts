import type { RoleCode } from '@/shared/types/auth.type'

interface AdminUserFormValues {
  fullname: string
  username: string
  password: string
  email: string
  phone: string
  roles: RoleCode[]
  employeeId: number | null
  unlinkEmployee: boolean
}

export type { AdminUserFormValues }
