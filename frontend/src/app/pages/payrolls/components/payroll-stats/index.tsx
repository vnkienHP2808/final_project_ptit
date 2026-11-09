import { Card, Flex, Tag } from 'antd'
import type { ReactNode } from 'react'
import type { PayrollTable } from '@/shared/types/payroll.type'
import { formatCurrency } from '@/shared/utils/number.util'
import { PAYROLL_STAGE_META, type PayrollStage, formatPayrollNumber, getPayrollDeductions } from '../../payroll.util'

interface PayrollStatsProps {
  table: PayrollTable | null
  stage: PayrollStage
  isLoading: boolean
}

interface StatCardProps {
  label: string
  value: ReactNode
  hint: string
  accent?: string
}

const StatCard = ({ label, value, hint, accent = 'text-slate-800' }: StatCardProps) => (
  <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
    <div className='text-xs font-medium tracking-wide text-slate-500 uppercase'>{label}</div>
    <div className={`mt-1 text-2xl font-semibold ${accent}`}>{value}</div>
    <div className='mt-1 text-xs text-slate-400'>{hint}</div>
  </Card>
)

const PayrollStats = ({ table, stage, isLoading }: PayrollStatsProps) => {
  const rows = table?.rows ?? []
  const totalOtHours = rows.reduce((sum, row) => sum + Number(row.otHours), 0)
  const totalIncome = rows.reduce((sum, row) => sum + Number(row.totalIncome), 0)
  const totalTax = rows.reduce((sum, row) => sum + Number(row.pitAmount), 0)
  const totalDeductions = rows.reduce((sum, row) => sum + getPayrollDeductions(row).total, 0)
  const meta = PAYROLL_STAGE_META[stage]

  return (
    <div className='grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6'>
      <StatCard
        label='Nhân viên'
        value={isLoading ? '—' : rows.length}
        hint={`${formatPayrollNumber(table?.standardDays ?? 0)} ngày công chuẩn`}
      />
      <StatCard
        label='Tổng thu nhập'
        value={isLoading ? '—' : formatCurrency(totalIncome)}
        hint='Trước khi khấu trừ'
        accent='text-sky-700'
      />
      <StatCard
        label='Tổng khấu trừ'
        value={isLoading ? '—' : `−${formatCurrency(totalDeductions)}`}
        hint='Bảo hiểm + thuế TNCN + khác'
        accent='text-rose-600'
      />
      <StatCard
        label='Tổng thuế TNCN'
        value={isLoading ? '—' : formatCurrency(totalTax)}
        hint='Của tất cả nhân viên trong kỳ'
        accent='text-amber-600'
      />
      <StatCard
        label='Tổng thực nhận'
        value={isLoading ? '—' : formatCurrency(Number(table?.totalNet ?? 0))}
        hint='Sau khi trừ các khoản'
        accent='text-emerald-600'
      />
      <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
        <div className='text-xs font-medium tracking-wide text-slate-500 uppercase'>Trạng thái</div>
        <Flex align='center' gap={8} className='mt-1 min-h-8'>
          <Tag color={meta.color} className='!mr-0'>
            {meta.label}
          </Tag>
        </Flex>
        <div className='mt-1 text-xs text-slate-400'>
          {isLoading ? 'Đang tải dữ liệu' : `${formatPayrollNumber(totalOtHours)} giờ làm thêm ban ngày`}
        </div>
      </Card>
    </div>
  )
}

export default PayrollStats
