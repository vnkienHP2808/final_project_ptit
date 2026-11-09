import { Money, StatCard, Tag } from '@/shared/design-system'
import type { PayrollTable } from '@/shared/types/payroll.type'
import { PAYROLL_STAGE_META, type PayrollStage, formatPayrollNumber, getPayrollDeductions } from '../../payroll.util'

interface PayrollStatsProps {
  table: PayrollTable | null
  stage: PayrollStage
  isLoading: boolean
}

const Hint = ({ children }: { children: string }) => <span className='text-text-muted text-xs'>{children}</span>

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
        icon='team'
        value={isLoading ? '—' : rows.length}
        footer={<Hint>{`${formatPayrollNumber(table?.standardDays ?? 0)} ngày công chuẩn`}</Hint>}
      />
      <StatCard
        label='Tổng thu nhập'
        icon='rise'
        value={isLoading ? '—' : <Money value={totalIncome} />}
        footer={<Hint>Trước khi khấu trừ</Hint>}
      />
      <StatCard
        label='Tổng khấu trừ'
        icon='fall'
        value={isLoading ? '—' : <Money value={-totalDeductions} tone='negative' />}
        footer={<Hint>Bảo hiểm + thuế TNCN + khác</Hint>}
      />
      <StatCard
        label='Tổng thuế TNCN'
        icon='audit'
        value={isLoading ? '—' : <Money value={totalTax} />}
        footer={<Hint>Của tất cả nhân viên trong kỳ</Hint>}
      />
      <StatCard
        label='Tổng thực nhận'
        icon='wallet'
        value={isLoading ? '—' : <Money value={Number(table?.totalNet ?? 0)} tone='positive' />}
        footer={<Hint>Sau khi trừ các khoản</Hint>}
      />
      <StatCard
        label='Trạng thái'
        icon='file-done'
        value={<Tag tone={meta.tone}>{meta.label}</Tag>}
        footer={
          <Hint>{isLoading ? 'Đang tải dữ liệu' : `${formatPayrollNumber(totalOtHours)} giờ làm thêm ban ngày`}</Hint>
        }
      />
    </div>
  )
}

export default PayrollStats
