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
    <div className='mx-auto flex max-w-7xl flex-col gap-5'>
      <DashboardHeader fullName={fullName} isRefreshing={isRefreshing} onRefresh={refresh} />

      <div className='grid gap-5 xl:grid-cols-3'>
        <div className='xl:col-span-2'>
          <RevenueSummaryCard
            resource={revenue}
            period={period}
            customRange={customRange}
            onPeriodChange={changePeriod}
            onCustomRangeChange={setCustomRange}
            onRetry={reload}
          />
        </div>
        <StaffCostCard resource={staffCost} month={staffMonth} onMonthChange={setStaffMonth} onRetry={reload} />
      </div>

      <RevenueChartCard resource={chart} onRetry={reload} />

      <div className='grid gap-5 xl:grid-cols-2'>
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
