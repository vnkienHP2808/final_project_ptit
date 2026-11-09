import dayjs from 'dayjs'
import type { PayrollRow, PayrollStatus, PayrollTable } from '@/shared/types/payroll.type'
import type { Tone } from '@/shared/design-system'
import { formatNumber } from '@/shared/utils/number.util'

type PayrollStage = 'EMPTY' | PayrollStatus | 'MIXED'

// Màu cũ của Ant Design: gold → warning, blue → info, green → success, red → danger, default → neutral
const PAYROLL_STATUS_META: Record<PayrollStatus, { label: string; tone: Tone }> = {
  DRAFT: { label: 'Bản nháp', tone: 'warning' },
  APPROVED: { label: 'Đã duyệt', tone: 'info' },
  PAID: { label: 'Đã chi lương', tone: 'success' }
}

const PAYROLL_STAGE_META: Record<PayrollStage, { label: string; tone: Tone }> = {
  EMPTY: { label: 'Chưa tính lương', tone: 'neutral' },
  DRAFT: { label: 'Bản nháp', tone: 'warning' },
  APPROVED: { label: 'Đã duyệt', tone: 'info' },
  PAID: { label: 'Đã chi lương', tone: 'success' },
  MIXED: { label: 'Chưa đồng nhất', tone: 'danger' }
}

// Công có thể lẻ (nửa công) nên bỏ số 0 thừa thay vì ép về số nguyên
const formatPayrollNumber = (value: number) => formatNumber(Number(value))

// Trạng thái chung của cả bảng: rỗng, đồng nhất một trạng thái, hoặc lệch trạng thái
const getPayrollStage = (table: PayrollTable | null): PayrollStage => {
  if (!table || table.rows.length === 0) return 'EMPTY'

  const statuses = new Set(table.rows.map((row) => row.status))
  if (statuses.size > 1) return 'MIXED'
  return table.rows[0].status
}

const isRowEditable = (row: PayrollRow) => row.status === 'DRAFT'

const isFutureMonth = (month: string) => dayjs(`${month}-01`).isAfter(dayjs(), 'month')

// Tổng hợp các khoản bị trừ khỏi thu nhập để mọi màn hình dùng cùng một con số.
const getPayrollDeductions = (row: PayrollRow) => {
  const insurance = Number(row.insuranceDeduction)
  const tax = Number(row.pitAmount)
  const other = Number(row.otherDeduction)

  return { insurance, tax, other, total: insurance + tax + other }
}

export {
  PAYROLL_STATUS_META,
  PAYROLL_STAGE_META,
  formatPayrollNumber,
  getPayrollDeductions,
  getPayrollStage,
  isRowEditable,
  isFutureMonth
}
export type { PayrollStage }
