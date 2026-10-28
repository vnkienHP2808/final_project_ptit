import http from '@/shared/services/http.service'
import type { ApiResponse } from '@/shared/types/http.type'
import type {
  DashboardRangeParams,
  DebtSummary,
  InventorySummary,
  RevenueChart,
  RevenueSummary,
  StaffCost
} from '@/shared/types/dashboard.type'

const dashboardService = {
  // GET /dashboard/revenue?period=&from=&to= - doanh thu, giá vốn, chi phí nhân sự, lợi nhuận và kỳ trước để so sánh
  getRevenue: (params: DashboardRangeParams) => http.get<ApiResponse<RevenueSummary>>('/dashboard/revenue', { params }),

  // GET /dashboard/inventory - tổng giá trị tồn kho và tối đa 10 biến thể sắp hết hàng
  getInventory: () => http.get<ApiResponse<InventorySummary>>('/dashboard/inventory'),

  // GET /dashboard/debts - phải trả nhà cung cấp và top nhà cung cấp còn nợ
  getDebts: () => http.get<ApiResponse<DebtSummary>>('/dashboard/debts'),

  // GET /dashboard/revenue-chart?period=&from=&to= - chuỗi doanh thu/lợi nhuận theo ngày (hoặc theo tháng), cùng kỳ với thẻ doanh thu
  getRevenueChart: (params: DashboardRangeParams) =>
    http.get<ApiResponse<RevenueChart>>('/dashboard/revenue-chart', { params }),

  // GET /dashboard/staff-cost?month=yyyy-MM - chi phí nhân sự của tháng
  getStaffCost: (month: string) => http.get<ApiResponse<StaffCost>>('/dashboard/staff-cost', { params: { month } }),

  // POST /dashboard/refresh - xóa cache dashboard để các lần GET sau đọc lại từ DB
  refresh: () => http.post<ApiResponse<null>>('/dashboard/refresh')
}

export default dashboardService
