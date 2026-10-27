import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type {
  BankTransactionDetail,
  BankTransactionListFilters,
  BankTransactionSummary,
  ResolveBankTransactionRequest
} from '@/shared/types/bank-transaction.type'

const bankTransactionService = {
  // GET /bank-transactions - lịch sử tiền vào, lọc theo trạng thái và đúng một ngày
  getList: (page: number, size: number, filters: BankTransactionListFilters) =>
    http.get<ApiResponse<SpringPage<BankTransactionSummary>>>('/bank-transactions', {
      params: { page, size, ...filters }
    }),

  // GET /bank-transactions/{id} - chi tiết kèm hóa đơn đã gán
  getDetail: (id: number) => http.get<ApiResponse<BankTransactionDetail>>(`/bank-transactions/${id}`),

  // POST /bank-transactions/{id}/resolve - gán hóa đơn hoặc đánh dấu đã hoàn tiền
  resolve: (id: number, payload: ResolveBankTransactionRequest) =>
    http.post<ApiResponse<null>>(`/bank-transactions/${id}/resolve`, payload)
}

export default bankTransactionService
