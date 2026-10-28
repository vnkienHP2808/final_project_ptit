import http from '@/shared/services/http.service'
import type { ApiResponse } from '@/shared/types/http.type'
import type { PayrollRow, PayrollTable, PayrollUpdateRequest } from '@/shared/types/payroll.type'

const payrollService = {
  // GET /payrolls?month – bảng lương của tháng, tháng chưa tính trả bảng rỗng kèm ghi chú
  getTable: (month: string) => http.get<ApiResponse<PayrollTable>>('/payrolls', { params: { month } }),

  // POST /payrolls/calculate?month – tính hoặc tính lại toàn bộ bảng lương
  calculate: (month: string) =>
    http.post<ApiResponse<PayrollTable>>('/payrolls/calculate', undefined, { params: { month } }),

  // PUT /payrolls/{id} – sửa tay phụ cấp/thưởng/khấu trừ của một dòng DRAFT
  updateRow: (id: number, payload: PayrollUpdateRequest) =>
    http.put<ApiResponse<PayrollRow>>(`/payrolls/${id}`, payload),

  // POST /payrolls/approve?month – DRAFT → APPROVED và khóa sổ tháng
  approve: (month: string) =>
    http.post<ApiResponse<PayrollTable>>('/payrolls/approve', undefined, { params: { month } }),

  // POST /payrolls/pay?month – APPROVED → PAID
  markPaid: (month: string) => http.post<ApiResponse<PayrollTable>>('/payrolls/pay', undefined, { params: { month } })
}

export default payrollService
