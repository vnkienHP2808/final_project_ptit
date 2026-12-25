// Khớp với các record response của DashboardController (api-specs/15-dashboard.yaml)
type DashboardPeriod =
  | 'TODAY'
  | 'YESTERDAY'
  | 'THIS_WEEK'
  | 'LAST_WEEK'
  | 'THIS_MONTH'
  | 'LAST_MONTH'
  | 'THIS_QUARTER'
  | 'LAST_QUARTER'
  | 'THIS_YEAR'
  | 'LAST_YEAR'
  | 'CUSTOM'

// Tham số chọn kỳ; from/to (yyyy-MM-dd) chỉ dùng khi period = CUSTOM
interface DashboardRangeParams {
  period: DashboardPeriod
  from?: string
  to?: string
}

// Số liệu kỳ liền trước (cùng độ dài) để so sánh
interface PreviousPeriod {
  fromDate: string
  toDate: string
  revenue: number
  profit: number
  orderCount: number
}

type VatMethod = 'DEDUCTION' | 'DIRECT' | 'UNKNOWN'

interface RevenueSummary {
  period: DashboardPeriod
  fromDate: string
  toDate: string
  revenue: number
  cogs: number
  staffCost: number
  profit: number
  orderCount: number
  previous: PreviousPeriod | null
  // Doanh thu có gồm thuế GTGT không, theo phương pháp kê khai GTGT trong hồ sơ thuế công ty
  revenueIncludesVat?: boolean
  vatMethod?: VatMethod
}

interface LowStockItem {
  variantId: number
  sku: string
  variantName: string
  productName: string
  stock: number
  minimumStock: number
}

interface InventorySummary {
  totalValue: number
  lowStockCount: number
  lowStockItems: LowStockItem[]
}

interface DashboardSupplierDebt {
  id: number
  code: string
  name: string
  totalDebt: number
  overdueDebt: number
  openingBalance: number
  orderDebt: number
}

interface DebtSummary {
  totalPayable: number
  payableCount: number
  payableOverdue: number
  supplierCount: number
  topSuppliers: DashboardSupplierDebt[]
}

// DAY: mỗi điểm là một ngày; MONTH: mỗi điểm là một tháng (kỳ dài hơn 92 ngày)
type ChartGranularity = 'DAY' | 'MONTH'

interface DailyRevenuePoint {
  // Ngày của điểm, hoặc ngày đầu của tháng trong kỳ khi granularity = MONTH
  date: string
  revenue: number
  // Đã trừ giá vốn và chi phí nhân sự phân bổ, cùng công thức với thẻ doanh thu
  profit: number
  orderCount: number
}

interface RevenueChart {
  days: number
  granularity: ChartGranularity
  fromDate: string
  toDate: string
  totalRevenue: number
  totalProfit: number
  totalOrders: number
  points: DailyRevenuePoint[]
  revenueIncludesVat?: boolean
  vatMethod?: VatMethod
}

interface StaffCost {
  month: string
  employeeCount: number
  totalCost: number
  estimated: boolean
}

export type {
  DashboardPeriod,
  DashboardRangeParams,
  PreviousPeriod,
  RevenueSummary,
  LowStockItem,
  InventorySummary,
  DashboardSupplierDebt,
  DebtSummary,
  ChartGranularity,
  DailyRevenuePoint,
  RevenueChart,
  StaffCost
}
