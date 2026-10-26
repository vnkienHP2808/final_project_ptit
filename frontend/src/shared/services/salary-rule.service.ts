import http from '@/shared/services/http.service'
import type { ApiResponse } from '@/shared/types/http.type'
import type {
  CreateSalaryRuleRequest,
  SalaryRule,
  SalaryRuleKey,
  SalaryRuleType,
  UpdateSalaryRuleRequest
} from '@/shared/types/salary-rule.type'

const salaryRuleService = {
  // GET /salary-rules?type&key – danh sách đầy đủ, không phân trang
  getList: (type?: SalaryRuleType, key?: SalaryRuleKey) =>
    http.get<ApiResponse<SalaryRule[]>>('/salary-rules', { params: { type, key } }),

  // GET /salary-rules/effective?date – bản đang có hiệu lực tại một ngày
  getEffective: (date?: string) => http.get<ApiResponse<SalaryRule[]>>('/salary-rules/effective', { params: { date } }),

  // GET /salary-rules/{id}
  getById: (id: number) => http.get<ApiResponse<SalaryRule>>(`/salary-rules/${id}`),

  // POST /salary-rules
  create: (payload: CreateSalaryRuleRequest) => http.post<ApiResponse<SalaryRule>>('/salary-rules', payload),

  // PUT /salary-rules/{id}
  update: (id: number, payload: UpdateSalaryRuleRequest) =>
    http.put<ApiResponse<SalaryRule>>(`/salary-rules/${id}`, payload),

  // DELETE /salary-rules/{id} – xóa cứng hoặc đóng hiệu lực tùy đã dùng hay chưa
  remove: (id: number) => http.delete<ApiResponse<null>>(`/salary-rules/${id}`)
}

export default salaryRuleService
