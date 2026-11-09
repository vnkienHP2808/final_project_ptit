import { Divider, Flex, Tag } from 'antd'
import {
  CalculatorOutlined,
  InfoCircleOutlined,
  MinusCircleOutlined,
  PlusCircleOutlined,
  WalletOutlined
} from '@ant-design/icons'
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
  default: 'font-medium text-slate-700',
  deduction: 'font-medium text-rose-600',
  reduction: 'font-medium text-emerald-600',
  strong: 'font-semibold text-slate-900',
  muted: 'font-medium text-slate-400'
}

const DetailLine = ({ label, hint, value, tone = 'default', badge }: DetailLineProps) => (
  <Flex justify='space-between' align='flex-start' gap={12}>
    <div className='min-w-0'>
      <Flex align='center' gap={6} wrap='wrap'>
        <span className='text-sm text-slate-700'>{label}</span>
        {badge ? (
          <Tag color='green' className='!mr-0 !text-[10px]'>
            {badge}
          </Tag>
        ) : null}
      </Flex>
      {hint ? <div className='mt-0.5 text-xs text-slate-400'>{hint}</div> : null}
    </div>
    <span className={`shrink-0 text-sm ${DETAIL_LINE_TONE[tone]}`}>
      {tone === 'deduction' || tone === 'reduction' ? '−' : ''}
      {formatCurrency(value)}
    </span>
  </Flex>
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
    <div className='space-y-4 rounded-2xl border border-slate-200/80 bg-white p-4'>
      <div className='grid gap-3 sm:grid-cols-3'>
        <div className='rounded-xl border border-sky-100 bg-sky-50/70 p-3'>
          <div className='text-[11px] font-semibold tracking-wide text-sky-600 uppercase'>Tổng thu nhập</div>
          <div className='mt-1 text-xl font-semibold text-sky-800'>{formatCurrency(totalIncome)}</div>
          <div className='mt-0.5 text-xs text-sky-600/80'>Trước khi khấu trừ</div>
        </div>

        <div className='rounded-xl border border-rose-100 bg-rose-50/70 p-3'>
          <div className='text-[11px] font-semibold tracking-wide text-rose-600 uppercase'>Tổng khấu trừ</div>
          <div className='mt-1 text-xl font-semibold text-rose-700'>−{formatCurrency(deductions.total)}</div>
          <div className='mt-0.5 text-xs text-rose-600/80'>
            {deductionRate.toLocaleString('vi-VN', { maximumFractionDigits: 1 })}% thu nhập
          </div>
          <div className='mt-2 h-1.5 overflow-hidden rounded-full bg-rose-100'>
            <div className='h-full rounded-full bg-rose-500' style={{ width: `${deductionRate}%` }} />
          </div>
        </div>

        <div className='rounded-xl border border-emerald-100 bg-emerald-50/70 p-3'>
          <div className='text-[11px] font-semibold tracking-wide text-emerald-600 uppercase'>Thực nhận</div>
          <div className='mt-1 text-xl font-semibold text-emerald-700'>{formatCurrency(netSalary)}</div>
          <div className='mt-0.5 text-xs text-emerald-600/80'>Sau khi trừ các khoản</div>
        </div>
      </div>

      <div className='grid gap-4 lg:grid-cols-2'>
        <div className='rounded-xl border border-slate-200 bg-white p-4'>
          <Flex align='center' gap={8}>
            <PlusCircleOutlined className='text-sky-500' />
            <span className='font-semibold text-slate-800'>Các khoản thu nhập</span>
          </Flex>

          <div className='mt-3 space-y-3'>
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

          <Divider className='!my-3' />
          <Flex justify='space-between' align='center' gap={12}>
            <span className='font-semibold text-slate-800'>Tổng thu nhập</span>
            <span className='font-semibold text-sky-700'>{formatCurrency(totalIncome)}</span>
          </Flex>
        </div>

        <div className='rounded-xl border border-rose-200/80 bg-rose-50/30 p-4'>
          <Flex align='center' gap={8}>
            <MinusCircleOutlined className='text-rose-500' />
            <span className='font-semibold text-slate-800'>Các khoản khấu trừ</span>
          </Flex>

          <div className='mt-3 space-y-3'>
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

          <Divider className='!my-3' />
          <Flex justify='space-between' align='center' gap={12}>
            <span className='font-semibold text-slate-800'>Tổng khấu trừ</span>
            <span className='font-semibold text-rose-700'>−{formatCurrency(deductions.total)}</span>
          </Flex>
        </div>
      </div>

      <div className='rounded-xl border border-amber-200/80 bg-amber-50/40 p-4'>
        <Flex align='center' gap={8} wrap='wrap'>
          <CalculatorOutlined className='text-amber-500' />
          <span className='font-semibold text-slate-800'>Cách tính thuế TNCN</span>
          <Tag color={probation ? 'orange' : 'blue'} className='!mr-0 !text-[10px]'>
            {probation ? 'Thử việc' : 'Có giảm trừ gia cảnh'}
          </Tag>
        </Flex>

        <div className='mt-3 space-y-3'>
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

        <Divider className='!my-3' />

        {probation ? (
          <div className='rounded-lg bg-white/70 px-3 py-2 text-xs text-amber-700'>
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
            <div className='mt-3 rounded-lg bg-white/70 px-3 py-2 text-xs text-slate-500'>
              Thu nhập tính thuế = Thu nhập chịu thuế sau bảo hiểm − Giảm trừ gia cảnh bản thân − Giảm trừ người phụ
              thuộc.
            </div>
          </>
        )}

        <Flex justify='space-between' align='center' gap={12} className='mt-3'>
          <span className='font-semibold text-slate-800'>Thuế TNCN phải nộp</span>
          <span className='font-semibold text-rose-700'>−{formatCurrency(deductions.tax)}</span>
        </Flex>
      </div>

      <div className='rounded-xl bg-slate-900 px-4 py-3 text-white'>
        <Flex justify='space-between' align='center' gap={12} wrap>
          <div className='min-w-0'>
            <div className='text-xs text-slate-300'>Thực nhận = Tổng thu nhập − Tổng khấu trừ</div>
            <div className='mt-1 text-sm font-medium text-slate-100'>
              {formatCurrency(totalIncome)} − {formatCurrency(deductions.total)} ={' '}
              <span className='font-semibold text-emerald-300'>{formatCurrency(netSalary)}</span>
            </div>
          </div>
          <div className='text-right'>
            <Flex align='center' justify='flex-end' gap={6} className='text-xs text-slate-300'>
              <WalletOutlined />
              <span>Chuyển cho nhân viên</span>
            </Flex>
            <div className='mt-0.5 text-xl font-bold text-emerald-300'>{formatCurrency(netSalary)}</div>
          </div>
        </Flex>
      </div>

      <div className='flex items-start gap-2 text-xs text-slate-500'>
        <InfoCircleOutlined className='mt-0.5 shrink-0 text-sky-500' />
        <span>
          Thuế TNCN được tính trên thu nhập tính thuế sau khi trừ bảo hiểm và giảm trừ gia cảnh, theo biểu thuế đang
          hiệu lực tại ngày cuối kỳ lương. Tiền làm thêm đúng mức luật được miễn thuế TNCN.
        </span>
      </div>
    </div>
  )
}

export default PayrollDetail
