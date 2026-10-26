export type LeaveType = 'ANNUAL' | 'UNPAID' | 'SICK' | 'MATERNITY'
export type LeaveStatus = 'PENDING' | 'APPROVED' | 'REJECTED'

export interface EmployeeRecord {
  id: number
  code: string
  fullName: string
  gender?: string
  dob?: string
  phone?: string
  email?: string
  department?: string
  position?: string
}

export interface LeaveRequest {
  id: number
  leaveType: LeaveType
  startDate: string
  endDate: string
  reason: string
  status: LeaveStatus
  rejectReason?: string | null
  createdAt: string
  requestedBy: string
  employee: EmployeeRecord
}

export interface CreateLeaveRequestPayload {
  leaveType: LeaveType
  startDate: string
  endDate: string
  reason: string
}

export interface LeaveRequestListParams {
  page: number
  size: number
  status?: LeaveStatus
}
