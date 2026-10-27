import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type {
  CreateCustomerRequest,
  Customer,
  CustomerGroup,
  CustomerGroupPolicy,
  CustomerInvoiceHistory,
  CustomerPos,
  UpdateCustomerRequest
} from '@/shared/types/customer.type'

const customerService = {
  // GET /customers – phân trang, tìm theo tên/mã/SĐT/email, lọc theo nhóm
  getList: (page: number, size: number, search?: string, group?: CustomerGroup) =>
    http.get<ApiResponse<SpringPage<Customer>>>('/customers', { params: { page, size, search, group } }),

  // POST /customers
  create: (payload: CreateCustomerRequest) => http.post<ApiResponse<Customer>>('/customers', payload),

  // PUT /customers/{id}
  update: (id: number, payload: UpdateCustomerRequest) => http.put<ApiResponse<Customer>>(`/customers/${id}`, payload),

  // DELETE /customers/{id} – xóa mềm
  remove: (id: number) => http.delete<ApiResponse<null>>(`/customers/${id}`),

  // GET /customers/{id}/invoices – lịch sử hóa đơn, mới nhất trước
  getInvoices: (id: number, page: number, size: number) =>
    http.get<ApiResponse<CustomerInvoiceHistory>>(`/customers/${id}/invoices`, { params: { page, size } }),

  // GET /customers/pos?phone=... - tra cứu khách khi bán hàng
  getPos: (phone: string) => http.get<ApiResponse<CustomerPos>>('/customers/pos', { params: { phone } }),

  // GET /customers/group-policies - chính sách nhóm dùng cho select tạo/sửa khách hàng
  getGroupPolicies: () => http.get<ApiResponse<CustomerGroupPolicy[]>>('/customers/group-policies')
}

export default customerService
