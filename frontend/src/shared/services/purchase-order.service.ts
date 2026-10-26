import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type {
  ImportProductRequest,
  PurchaseOrderDetail,
  PurchaseOrderListItem
} from '@/shared/types/purchase-order.type'

const purchaseOrderService = {
  // POST /purchase-orders/import – tạo phiếu nhập (draft=true chỉ lưu nháp)
  importProduct: (payload: ImportProductRequest) =>
    http.post<ApiResponse<PurchaseOrderDetail>>('/purchase-orders/import', payload),

  // GET /purchase-orders – lọc theo nhà cung cấp và ngày nhập
  getList: (page: number, size: number, supplierId?: number, date?: string) =>
    http.get<ApiResponse<SpringPage<PurchaseOrderListItem>>>('/purchase-orders', {
      params: { page, size, supplierId, date }
    }),

  // GET /purchase-orders/{id}
  getDetail: (id: number) => http.get<ApiResponse<PurchaseOrderDetail>>(`/purchase-orders/${id}`)
}

export default purchaseOrderService
