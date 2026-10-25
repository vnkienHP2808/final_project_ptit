import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type { Employee, EmployeeListParams } from '@/shared/types/employee.type'

export interface LinkUserResult {
  username: string
  // true khi liên kết lại vào tài khoản cũ đã bị gỡ trước đó
  reused: boolean
}

const employeeService = {
  getList: (params: EmployeeListParams) => http.get<ApiResponse<SpringPage<Employee>>>('/employees', { params }),

  create: (formData: FormData) =>
    http.post<ApiResponse<Employee>>('/employees', formData, {
      headers: { 'Content-Type': undefined }
    }),

  update: (id: number, formData: FormData) =>
    http.put<ApiResponse<Employee>>(`/employees/${id}`, formData, {
      headers: { 'Content-Type': undefined }
    }),

  delete: (id: number) => http.delete<ApiResponse<null>>(`/employees/${id}`),

  replaceContract: (id: number, file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    return http.put<ApiResponse<Employee>>(`/employees/${id}/contract`, formData, {
      headers: { 'Content-Type': undefined }
    })
  },

  linkUser: (id: number, roleCodes: string[]) =>
    http.post<ApiResponse<LinkUserResult>>(`/employees/${id}/link-user`, { roleCodes }),

  unlink: (id: number) => http.post<ApiResponse<null>>(`/employees/${id}/unlink`)
}

export default employeeService
