import type { ReactNode } from 'react'
import { Divider, Icon, Money, Tag, type IconName } from '@/shared/design-system'
import type { PayrollRow } from '@/shared/types/payroll.type'
import { formatCurrency, formatNumber } from '@/shared/utils/number.util'
import { getPayrollDeductions } from '../../payroll.util'

interface PayrollDetailProps {
  row: PayrollRow
}

type DetailLineTone = 'default' | 'deduction' | 'reduction' | 'strong' | 'muted'

interface DetailLineProps {
  label: string
  hint?: string
  value: number
  tone?: DetailLineTone
  badge?: string
}

const DETAIL_LINE_TONE: Record<DetailLineTone, string> = {
  default: 'font-medium text-text-body',
  deduction: 'font-medium text-status-danger-fg',
  reduction: 'font-medium text-status-success-fg',
  strong: 'font-semibold text-text-strong',
  muted: 'font-medium text-text-muted'
}

const DetailLine = ({ label, hint, value, tone = 'default', badge }: DetailLineProps) => (
  <div className='flex items-start justify-between gap-3'>
    <div className='min-w-0'>
      <div className='flex flex-wrap items-center gap-1.5'>
        <span className='text-text-body text-sm'>{label}</span>
        {badge ? <Tag tone='success'>{badge}</Tag> : null}
      </div>
      {hint ? <div className='text-text-muted mt-0.5 text-xs'>{hint}</div> : null}
    </div>
    {/* Khấu trừ và giảm trừ hiện dấu trừ thật trước số tiền như bản cũ */}
    <Money
      value={tone === 'deduction' || tone === 'reduction' ? -value : value}
      className={`shrink-0 text-sm ${DETAIL_LINE_TONE[tone]}`}
    />
  </div>
)

interface SectionTitleProps {
  icon: IconName
  iconClassName: string
  children: ReactNode
}

const SectionTitle = ({ icon, iconClassName, children }: SectionTitleProps) => (
  <div className='flex flex-wrap items-center gap-2'>
    <Icon name={icon} className={iconClassName} />
    <span className='text-text-strong font-semibold'>{children}</span>
  </div>
)

const TotalLine = ({ label, value, className }: { label: string; value: number; className: string }) => (
  <div className='flex items-center justify-between gap-3'>
    <span className='text-text-strong font-semibold'>{label}</span>
    <Money value={value} strong className={className} />
  </div>
)

const PayrollDetail = ({ row }: PayrollDetailProps) => {
  const deductions = getPayrollDeductions(row)
  const totalIncome = Number(row.totalIncome)
  const netSalary = Number(row.netSalary)
  const otAmount = Number(row.otAmount)
  const selfDeduction = Number(row.selfDeduction ?? 0)
  const dependentDeduction = Number(row.dependentDeduction ?? 0)
  const dependentsCount = Number(row.dependentsCount ?? 0)
  const probation = Boolean(row.probation)
  const taxableBase = Math.max(0, totalIncome - otAmount - deductions.insurance)
  const deductionRate = totalIncome > 0 ? Math.min((deductions.total / totalIncome) * 100, 100) : 0

  return (
    <div className='flex flex-col gap-4'>
      <div className='grid gap-3 sm:grid-cols-3'>
        <div className='rounded-card border-status-info-border bg-status-info-bg border p-3'>
          <div className='text-status-info-fg text-[11px] font-semibold tracking-wide uppercase'>Tổng thu nhập</div>
          <Money value={totalIncome} className='text-text-strong mt-1 block text-xl font-semibold' />
          <div className='text-text-secondary mt-0.5 text-xs'>Trước khi khấu trừ</div>
        </div>

        <div className='rounded-card border-status-danger-border bg-status-danger-bg border p-3'>
          <div className='text-status-danger-fg text-[11px] font-semibold tracking-wide uppercase'>Tổng khấu trừ</div>
          <Money value={-deductions.total} className='text-status-danger-fg mt-1 block text-xl font-semibold' />
          <div className='text-text-secondary mt-0.5 text-xs'>
            {deductionRate.toLocaleString('vi-VN', { maximumFractionDigits: 1 })}% thu nhập
          </div>
          <div className='bg-surface-card mt-2 h-1.5 overflow-hidden rounded-full'>
            <div className='bg-status-danger-solid h-full rounded-full' style={{ width: `${deductionRate}%` }} />
          </div>
        </div>

        <div className='rounded-card border-status-success-border bg-status-success-bg border p-3'>
          <div className='text-status-success-fg text-[11px] font-semibold tracking-wide uppercase'>Thực nhận</div>
          <Money value={netSalary} className='text-status-success-fg mt-1 block text-xl font-semibold' />
          <div className='text-text-secondary mt-0.5 text-xs'>Sau khi trừ các khoản</div>
        </div>
      </div>

      <div className='grid gap-4 lg:grid-cols-2'>
        <div className='rounded-card border-border-subtle bg-surface-card border p-4'>
          <SectionTitle icon='plus-circle' iconClassName='text-status-info-fg'>
            Các khoản thu nhập
          </SectionTitle>

          <div className='mt-3 flex flex-col gap-3'>
            <DetailLine
              label='Lương theo công'
              hint={`${formatNumber(Number(row.workDays))}/${row.standardDays} công`}
              value={Number(row.attendanceSalary)}
            />
            <DetailLine
              label='Làm thêm giờ'
              hint={
                otAmount > 0
                  ? `${formatNumber(Number(row.otHours))} giờ · được miễn thuế TNCN`
                  : `${formatNumber(Number(row.otHours))} giờ`
              }
              value={otAmount}
              badge={otAmount > 0 ? 'Miễn thuế' : undefined}
            />
            <DetailLine label='Phụ cấp' value={Number(row.allowance)} />
            <DetailLine label='Thưởng' value={Number(row.bonus)} />
          </div>

          <Divider />
          <TotalLine label='Tổng thu nhập' value={totalIncome} className='text-status-info-fg' />
        </div>

        <div className='rounded-card border-status-danger-border bg-surface-card border p-4'>
          <SectionTitle icon='minus-circle' iconClassName='text-status-danger-fg'>
            Các khoản khấu trừ
          </SectionTitle>

          <div className='mt-3 flex flex-col gap-3'>
            <DetailLine
              label='Bảo hiểm (BHXH + BHYT + BHTN)'
              hint={`Lương đóng bảo hiểm: ${formatCurrency(Number(row.insuranceBase))}`}
              value={deductions.insurance}
              tone='deduction'
            />
            <DetailLine
              label='Thuế TNCN'
              hint={
                probation
                  ? 'Khấu trừ theo quy định thuế TNCN cho hợp đồng thử việc'
                  : `Thu nhập tính thuế: ${formatCurrency(Number(row.taxableIncome))}`
              }
              value={deductions.tax}
              tone='deduction'
            />
            <DetailLine
              label='Khấu trừ khác'
              hint='Khoản khấu trừ nhập tay trên bảng lương'
              value={deductions.other}
              tone='deduction'
            />
          </div>

          <Divider />
          <TotalLine label='Tổng khấu trừ' value={-deductions.total} className='text-status-danger-fg' />
        </div>
      </div>

      <div className='rounded-card border-status-warning-border bg-status-warning-bg border p-4'>
        <div className='flex flex-wrap items-center gap-2'>
          <Icon name='calculator' className='text-status-warning-fg' />
          <span className='text-text-strong font-semibold'>Cách tính thuế TNCN</span>
          <Tag tone={probation ? 'attention' : 'info'}>{probation ? 'Thử việc' : 'Có giảm trừ gia cảnh'}</Tag>
        </div>

        <div className='mt-3 flex flex-col gap-3'>
          <DetailLine
            label='Thu nhập chịu thuế sau bảo hiểm'
            hint='Tổng thu nhập − làm thêm miễn thuế − bảo hiểm'
            value={taxableBase}
          />
          <DetailLine
            label='Giảm trừ gia cảnh bản thân'
            hint={
              probation ? 'Không áp dụng cho hợp đồng thử việc' : 'Mức giảm trừ theo quy tắc đang hiệu lực tại kỳ lương'
            }
            value={selfDeduction}
            tone={probation ? 'muted' : 'reduction'}
          />
          {!probation && (
            <DetailLine
              label='Giảm trừ người phụ thuộc'
              hint={dependentsCount > 0 ? `${dependentsCount} người phụ thuộc` : 'Chưa khai người phụ thuộc'}
              value={dependentDeduction}
              tone='reduction'
            />
          )}
        </div>

        <Divider />

        {probation ? (
          <div className='rounded-control bg-surface-card text-status-warning-fg px-3 py-2 text-xs'>
            Hợp đồng thử việc không áp dụng giảm trừ gia cảnh. Thuế TNCN được khấu trừ theo quy định thử việc.
          </div>
        ) : (
          <>
            <DetailLine
              label='Thu nhập tính thuế'
              hint='Không âm; dùng làm căn cứ tính thuế lũy tiến'
              value={Number(row.taxableIncome)}
              tone='strong'
            />
            <div className='rounded-control bg-surface-card text-text-secondary mt-3 px-3 py-2 text-xs'>
              Thu nhập tính thuế = Thu nhập chịu thuế sau bảo hiểm − Giảm trừ gia cảnh bản thân − Giảm trừ người phụ
              thuộc.
            </div>
          </>
        )}

        <div className='mt-3'>
          <TotalLine label='Thuế TNCN phải nộp' value={-deductions.tax} className='text-status-danger-fg' />
        </div>
      </div>

      <div className='rounded-card border-status-success-border bg-status-success-bg border px-4 py-3'>
        <div className='flex flex-wrap items-center justify-between gap-3'>
          <div className='min-w-0'>
            <div className='text-text-secondary text-xs'>Thực nhận = Tổng thu nhập − Tổng khấu trừ</div>
            <div className='text-text-body mt-1 text-sm font-medium'>
              {formatCurrency(totalIncome)} − {formatCurrency(deductions.total)} ={' '}
              <span className='text-status-success-fg font-semibold'>{formatCurrency(netSalary)}</span>
            </div>
          </div>
          <div className='text-right'>
            <div className='text-text-secondary flex items-center justify-end gap-1.5 text-xs'>
              <Icon name='wallet' />
              <span>Chuyển cho nhân viên</span>
            </div>
            <Money value={netSalary} className='text-status-success-fg mt-0.5 block text-xl font-bold' />
          </div>
        </div>
      </div>

      <div className='text-text-secondary flex items-start gap-2 text-xs'>
        <Icon name='info-circle' className='text-status-info-fg mt-0.5 shrink-0' />
        <span>
          Thuế TNCN được tính trên thu nhập tính thuế sau khi trừ bảo hiểm và giảm trừ gia cảnh, theo biểu thuế đang
          hiệu lực tại ngày cuối kỳ lương. Tiền làm thêm đúng mức luật được miễn thuế TNCN.
        </span>
      </div>
    </div>
  )
}

export default PayrollDetail
