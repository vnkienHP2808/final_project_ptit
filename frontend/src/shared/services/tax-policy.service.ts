import http from '@/shared/services/http.service'
import type { ApiResponse } from '@/shared/types/http.type'
import type { CreateTaxPolicyRequest, TaxPolicy, UpdateTaxPolicyRequest } from '@/shared/types/tax-policy.type'

const taxPolicyService = {
  // GET /tax-policies – toàn bộ lịch sử biểu thuế
  getList: () => http.get<ApiResponse<TaxPolicy[]>>('/tax-policies'),

  // GET /tax-policies/effective?date – biểu thuế đang hiệu lực (data có thể null)
  getEffective: (date?: string) =>
    http.get<ApiResponse<TaxPolicy | null>>('/tax-policies/effective', { params: { date } }),

  // GET /tax-policies/{id}
  getById: (id: number) => http.get<ApiResponse<TaxPolicy>>(`/tax-policies/${id}`),

  // POST /tax-policies
  create: (payload: CreateTaxPolicyRequest) => http.post<ApiResponse<TaxPolicy>>('/tax-policies', payload),

  // PUT /tax-policies/{id}
  update: (id: number, payload: UpdateTaxPolicyRequest) =>
    http.put<ApiResponse<TaxPolicy>>(`/tax-policies/${id}`, payload),

  // DELETE /tax-policies/{id}
  remove: (id: number) => http.delete<ApiResponse<null>>(`/tax-policies/${id}`)
}

export default taxPolicyService
