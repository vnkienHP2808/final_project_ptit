import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type {
  CreateLeaveRequestPayload,
  LeaveRequest,
  LeaveRequestListParams
} from '@/shared/types/leave-request.type'

const leaveRequestService = {
  create: (payload: CreateLeaveRequestPayload) =>
    http.post<ApiResponse<LeaveRequest>>('/leave-requests', payload),

  createOnBehalf: (employeeId: number, payload: CreateLeaveRequestPayload) =>
    http.post<ApiResponse<LeaveRequest>>(`/leave-requests/on-behalf?employeeId=${employeeId}`, payload),

  getMy: (params: LeaveRequestListParams) =>
    http.get<ApiResponse<SpringPage<LeaveRequest>>>('/leave-requests/employee', { params }),

  getAdminList: (params: LeaveRequestListParams) =>
    http.get<ApiResponse<SpringPage<LeaveRequest>>>('/leave-requests/admin', { params }),

  getDetail: (id: number) => http.get<ApiResponse<LeaveRequest>>(`/leave-requests/${id}`),

  approve: (id: number) => http.put<ApiResponse<LeaveRequest>>(`/leave-requests/approve/${id}`),

  reject: (id: number, reason: string) =>
    http.put<ApiResponse<LeaveRequest>>(`/leave-requests/reject/${id}`, { reason })
}

export default leaveRequestService
