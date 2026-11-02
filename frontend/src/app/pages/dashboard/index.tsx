import useAuthenHook from '@/shared/hook/useAuthenHook'
import type { RoleCode } from '@/shared/types/auth.type'
import DashboardFallback from './components/dashboard-fallback'
import DashboardHeader from './components/dashboard-header'
import DebtSummaryCard from './components/debt-summary'
import InventorySummaryCard from './components/inventory-summary'
import RevenueChartCard from './components/revenue-chart'
import RevenueSummaryCard from './components/revenue-summary'
import StaffCostCard from './components/staff-cost'
import useDashboard from './hooks/use-dashboard'

const DASHBOARD_ROLES: RoleCode[] = ['ADMIN', 'OWNER']

interface DashboardContentProps {
  fullName: string
}

const DashboardContent = ({ fullName }: DashboardContentProps) => {
  const {
    period,
    changePeriod,
    customRange,
    setCustomRange,
    staffMonth,
    setStaffMonth,
    revenue,
    inventory,
    debts,
    chart,
    staffCost,
    isRefreshing,
    refresh,
    reload
  } = useDashboard()

  return (
    <div className='flex w-full min-w-0 flex-col gap-5'>
      <DashboardHeader fullName={fullName} isRefreshing={isRefreshing} onRefresh={refresh} />

      <RevenueSummaryCard
        resource={revenue}
        period={period}
        customRange={customRange}
        onPeriodChange={changePeriod}
        onCustomRangeChange={setCustomRange}
        onRetry={reload}
      />

      <div className='app-dashboard-primary grid items-start gap-4'>
        <RevenueChartCard resource={chart} onRetry={reload} />
        <StaffCostCard resource={staffCost} month={staffMonth} onMonthChange={setStaffMonth} onRetry={reload} />
      </div>

      <div className='app-dashboard-secondary grid items-start gap-4'>
        <DebtSummaryCard resource={debts} onRetry={reload} />
        <InventorySummaryCard resource={inventory} onRetry={reload} />
      </div>
    </div>
  )
}

const DashboardPage = () => {
  const { user } = useAuthenHook()
  const canViewDashboard = user?.roles.some((role) => DASHBOARD_ROLES.includes(role)) ?? false

  if (!canViewDashboard) return <DashboardFallback user={user} />

  return <DashboardContent fullName={user?.fullName || user?.username || 'bạn'} />
}

export default DashboardPage
