// Khớp với PayrollRowResponse / PayrollTableResponse trong 12-payrolls.yaml
type PayrollStatus = 'DRAFT' | 'APPROVED' | 'PAID'

interface PayrollRow {
  id: number
  employeeId: number
  employeeCode: string
  fullName: string
  baseSalary: number
  standardDays: number
  workDays: number
  attendanceSalary: number
  otHours: number
  otAmount: number
  allowance: number
  bonus: number
  totalIncome: number
  insuranceBase: number
  insuranceDeduction: number
  selfDeduction: number
  dependentDeduction: number
  dependentsCount: number
  probation: boolean
  taxableIncome: number
  pitAmount: number
  otherDeduction: number
  netSalary: number
  status: PayrollStatus
}

interface PayrollTable {
  period: string
  standardDays: number
  locked: boolean
  rows: PayrollRow[]
  totalNet: number
  notes: string[]
}

interface PayrollUpdateRequest {
  allowance: number
  bonus: number
  otherDeduction: number
}

export type { PayrollStatus, PayrollRow, PayrollTable, PayrollUpdateRequest }
