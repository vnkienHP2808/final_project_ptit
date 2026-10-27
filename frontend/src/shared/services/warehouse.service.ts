import http from '@/shared/services/http.service'
import type { ApiResponse } from '@/shared/types/http.type'
import type { Warehouse } from '@/shared/types/warehouse.type'

const warehouseService = {
  // GET /warehouses - danh sách kho dùng cho hóa đơn và kiểm kê
  getList: () => http.get<ApiResponse<Warehouse[]>>('/warehouses')
}

export default warehouseService
