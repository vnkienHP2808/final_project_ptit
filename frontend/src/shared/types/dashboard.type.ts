// Khớp với các record response của DashboardController (api-specs/15-dashboard.yaml)
type DashboardPeriod = 'TODAY' | 'THIS_WEEK' | 'THIS_MONTH' | 'THIS_QUARTER' | 'THIS_YEAR'

interface RevenueSummary {
  period: DashboardPeriod
  fromDate: string
  toDate: string
  revenue: number
  cogs: number
  staffCost: number
  profit: number
  orderCount: number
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

interface DebtSummary {
  totalReceivable: number
  receivableCount: number
  totalPayable: number
  payableCount: number
  payableOverdue: number
}

interface DailyRevenuePoint {
  date: string
  revenue: number
  profit: number
  orderCount: number
}

interface RevenueChart {
  days: number
  points: DailyRevenuePoint[]
}

interface StaffCost {
  month: string
  employeeCount: number
  totalCost: number
  estimated: boolean
}

export type {
  DashboardPeriod,
  RevenueSummary,
  LowStockItem,
  InventorySummary,
  DebtSummary,
  DailyRevenuePoint,
  RevenueChart,
  StaffCost
}
