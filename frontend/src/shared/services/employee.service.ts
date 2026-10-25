import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type {
  CreateEmployeeRequest,
  Employee,
  EmployeeListParams,
  UpdateEmployeeRequest
} from '@/shared/types/employee.type'

const employeeService = {
  getList: (params: EmployeeListParams) => http.get<ApiResponse<SpringPage<Employee>>>('/employees', { params }),

  // multipart/form-data: "data" là JSON (phải có type application/json), "contractFile"/"photo" là file
  create: (payload: CreateEmployeeRequest, contractFile?: File | null, photo?: File | null) => {
    const formData = new FormData()
    formData.append('data', new Blob([JSON.stringify(payload)], { type: 'application/json' }))
    if (contractFile) formData.append('contractFile', contractFile)
    if (photo) formData.append('photo', photo)
    return http.post<ApiResponse<Employee>>('/employees', formData)
  },

  // hợp đồng thay riêng qua replaceContract; ở đây chỉ nhận ảnh thẻ
  update: (id: number, payload: UpdateEmployeeRequest, photo?: File | null) => {
    const formData = new FormData()
    formData.append('data', new Blob([JSON.stringify(payload)], { type: 'application/json' }))
    if (photo) formData.append('photo', photo)
    return http.put<ApiResponse<Employee>>(`/employees/${id}`, formData)
  },

  delete: (id: number) => http.delete<ApiResponse<null>>(`/employees/${id}`),

  replaceContract: (id: number, file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    return http.put<ApiResponse<Employee>>(`/employees/${id}/contract`, formData)
  },

  linkUser: (id: number, roleCodes: string[]) =>
    http.post<ApiResponse<null>>(`/employees/${id}/link-user`, { roleCodes }),

  unlink: (id: number) => http.post<ApiResponse<null>>(`/employees/${id}/unlink`)
}

export default employeeService
