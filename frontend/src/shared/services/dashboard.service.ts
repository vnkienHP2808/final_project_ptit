import http from '@/shared/services/http.service'
import type { ApiResponse } from '@/shared/types/http.type'
import type {
  DashboardPeriod,
  DebtSummary,
  InventorySummary,
  RevenueChart,
  RevenueSummary,
  StaffCost
} from '@/shared/types/dashboard.type'

const dashboardService = {
  // GET /dashboard/revenue?period= - doanh thu, giá vốn, chi phí nhân sự và lợi nhuận theo kỳ
  getRevenue: (period: DashboardPeriod) =>
    http.get<ApiResponse<RevenueSummary>>('/dashboard/revenue', { params: { period } }),

  // GET /dashboard/inventory - tổng giá trị tồn kho và tối đa 10 biến thể sắp hết hàng
  getInventory: () => http.get<ApiResponse<InventorySummary>>('/dashboard/inventory'),

  // GET /dashboard/debts - phải trả nhà cung cấp và top nhà cung cấp còn nợ
  getDebts: () => http.get<ApiResponse<DebtSummary>>('/dashboard/debts'),

  // GET /dashboard/revenue-chart?days= - chuỗi doanh thu/lợi nhuận theo ngày, days trong khoảng 1..31
  getRevenueChart: (days: number) =>
    http.get<ApiResponse<RevenueChart>>('/dashboard/revenue-chart', { params: { days } }),

  // GET /dashboard/staff-cost?month=yyyy-MM - chi phí nhân sự của tháng
  getStaffCost: (month: string) => http.get<ApiResponse<StaffCost>>('/dashboard/staff-cost', { params: { month } }),

  // POST /dashboard/refresh - xóa cache dashboard để các lần GET sau đọc lại từ DB
  refresh: () => http.post<ApiResponse<null>>('/dashboard/refresh')
}

export default dashboardService
