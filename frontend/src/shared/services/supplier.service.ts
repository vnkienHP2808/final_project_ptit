import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type {
  CreateSupplierPaymentRequest,
  CreateSupplierRequest,
  OpeningPaymentResult,
  PayOpeningBalanceRequest,
  Supplier,
  SupplierDebtDetail,
  SupplierDebtSummary,
  SupplierPayment,
  SupplierPaymentDetail,
  SupplierPurchaseOrderSummary,
  SupplierStatus,
  UpdateSupplierRequest
} from '@/shared/types/supplier.type'

const supplierService = {
  // GET /suppliers – phân trang, tìm theo tên, lọc trạng thái
  getList: (page: number, size: number, search?: string, status?: SupplierStatus) =>
    http.get<ApiResponse<SpringPage<Supplier>>>('/suppliers', { params: { page, size, search, status } }),

  // POST /suppliers
  create: (payload: CreateSupplierRequest) => http.post<ApiResponse<Supplier>>('/suppliers', payload),

  // PUT /suppliers/{id}
  update: (id: number, payload: UpdateSupplierRequest) => http.put<ApiResponse<Supplier>>(`/suppliers/${id}`, payload),

  // POST /suppliers/{id}/lock – chỉ khóa được khi không còn công nợ
  lock: (id: number) => http.post<ApiResponse<null>>(`/suppliers/${id}/lock`),

  // POST /suppliers/{id}/unlock
  unlock: (id: number) => http.post<ApiResponse<null>>(`/suppliers/${id}/unlock`),

  // GET /suppliers/{id}/purchase-orders – lịch sử phiếu nhập
  getPurchaseOrders: (id: number, page: number, size: number) =>
    http.get<ApiResponse<SpringPage<SupplierPurchaseOrderSummary>>>(`/suppliers/${id}/purchase-orders`, {
      params: { page, size }
    }),

  // GET /suppliers/{id}/payments – lịch sử phiếu chi
  getPayments: (id: number, page: number, size: number) =>
    http.get<ApiResponse<SpringPage<SupplierPayment>>>(`/suppliers/${id}/payments`, { params: { page, size } }),

  // GET /suppliers/payments/{paymentId} – chi tiết phiếu chi kèm phân bổ vào các phiếu nhập
  getPaymentDetail: (paymentId: number) =>
    http.get<ApiResponse<SupplierPaymentDetail>>(`/suppliers/payments/${paymentId}`),

  // GET /suppliers/debts – danh sách công nợ phải trả
  getDebts: (page: number, size: number, search?: string) =>
    http.get<ApiResponse<SpringPage<SupplierDebtSummary>>>('/suppliers/debts', { params: { page, size, search } }),

  // GET /suppliers/{id}/debts – chi tiết công nợ (nợ đầu kỳ + các phiếu nhập còn nợ)
  getDebtDetail: (id: number) => http.get<ApiResponse<SupplierDebtDetail>>(`/suppliers/${id}/debts`),

  // POST /suppliers/payments – trả tiền phiếu nhập, phân bổ FIFO hoặc MANUAL
  createPayment: (payload: CreateSupplierPaymentRequest) =>
    http.post<ApiResponse<SupplierPaymentDetail>>('/suppliers/payments', payload),

  // POST /suppliers/{id}/opening-payments – trả trực tiếp nợ đầu kỳ
  payOpeningBalance: (id: number, payload: PayOpeningBalanceRequest) =>
    http.post<ApiResponse<OpeningPaymentResult>>(`/suppliers/${id}/opening-payments`, payload)
}

export default supplierService
