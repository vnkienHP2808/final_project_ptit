import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type {
  CreateInvoiceRequest,
  CreateInvoiceReturnRequest,
  InitTransferResponse,
  InvoiceDetail,
  InvoiceListFilters,
  InvoiceSummary,
  ReturnableInvoice
} from '@/shared/types/invoice.type'

const invoiceService = {
  // GET /invoices - lịch sử bán hàng/trả hàng, lọc theo khoảng thời gian/khách hàng/hình thức thanh toán/loại
  getList: (page: number, size: number, filters: InvoiceListFilters) =>
    http.get<ApiResponse<SpringPage<InvoiceSummary>>>('/invoices', {
      params: { page, size, ...filters }
    }),

  // GET /invoices/{id} - chi tiết hóa đơn
  getDetail: (id: number) => http.get<ApiResponse<InvoiceDetail>>(`/invoices/${id}`),

  // POST /invoices/cash - bán tiền mặt, hoàn tất ngay
  createCash: (payload: CreateInvoiceRequest) => http.post<ApiResponse<InvoiceDetail>>('/invoices/cash', payload),

  // POST /invoices/transfer/init - lưu DRAFT và sinh QR chuyển khoản
  initTransfer: (payload: CreateInvoiceRequest) =>
    http.post<ApiResponse<InitTransferResponse>>('/invoices/transfer/init', payload),

  // POST /invoices/transfer/{id}/confirm - xác nhận đã nhận tiền
  confirmTransfer: (id: number) => http.post<ApiResponse<InvoiceDetail>>(`/invoices/transfer/${id}/confirm`),

  // POST /invoices/transfer/{id}/cancel - hủy hóa đơn chờ chuyển khoản
  cancelTransfer: (id: number) => http.post<ApiResponse<null>>(`/invoices/transfer/${id}/cancel`),

  // GET /invoices/{id}/returnable - các dòng còn có thể trả của hóa đơn bán
  getReturnable: (id: number) => http.get<ApiResponse<ReturnableInvoice>>(`/invoices/${id}/returnable`),

  // POST /invoices/returns - lập phiếu trả hàng cho hóa đơn bán
  createReturn: (payload: CreateInvoiceReturnRequest) =>
    http.post<ApiResponse<InvoiceDetail>>('/invoices/returns', payload),

  // GET /invoices/{id}/returns - lịch sử các phiếu trả hàng của hóa đơn bán (mới nhất trước)
  getReturns: (id: number) => http.get<ApiResponse<InvoiceSummary[]>>(`/invoices/${id}/returns`)
}

export default invoiceService
