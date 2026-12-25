import http from '@/shared/services/http.service'
import type { ApiResponse } from '@/shared/types/http.type'
import type {
  Company,
  UpdateBankAccountRequest,
  UpdateCompanyRequest,
  UpdateTaxProfileRequest
} from '@/shared/types/company.type'

const companyService = {
  // GET /company – hồ sơ doanh nghiệp (chỉ 1 dòng dữ liệu)
  get: () => http.get<ApiResponse<Company>>('/company'),

  // PUT /company/{id} – cập nhật thông tin doanh nghiệp (tên, MST, địa chỉ, SĐT, email)
  update: (id: number, payload: UpdateCompanyRequest) => http.put<ApiResponse<Company>>(`/company/${id}`, payload),

  // PUT /company/{id}/bank-account – cập nhật tài khoản nhận chuyển khoản
  updateBankAccount: (id: number, payload: UpdateBankAccountRequest) =>
    http.put<ApiResponse<Company>>(`/company/${id}/bank-account`, payload),

  // Hồ sơ thuế dùng chung cho Trợ lý AI, lưu riêng như tài khoản ngân hàng
  updateTaxProfile: (id: number, payload: UpdateTaxProfileRequest) =>
    http.put<ApiResponse<Company>>(`/company/${id}/tax-profile`, payload)
}

export default companyService
