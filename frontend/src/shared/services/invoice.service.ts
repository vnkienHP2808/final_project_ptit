import http from '@/shared/services/http.service'
import type { ApiResponse } from '@/shared/types/http.type'
import type { InvoiceDetail } from '@/shared/types/invoice.type'

const invoiceService = {
  // GET /invoices/{id} – chi tiết hóa đơn (xem lại / in lại bill)
  getDetail: (id: number) => http.get<ApiResponse<InvoiceDetail>>(`/invoices/${id}`)
}

export default invoiceService
