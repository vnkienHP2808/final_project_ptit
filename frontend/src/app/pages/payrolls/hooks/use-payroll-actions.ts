import { useState } from 'react'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import payrollService from '@/shared/services/payroll.service'
import type { PayrollRow, PayrollUpdateRequest } from '@/shared/types/payroll.type'
import { getErrorMessage } from '@/shared/utils/error.util'

type PayrollAction = 'calculate' | 'approve' | 'pay'

export type { PayrollAction }

interface UsePayrollActionsOptions {
  month: string
  onReload: () => void
}

const usePayrollActions = ({ month, onReload }: UsePayrollActionsOptions) => {
  const { showSuccess, showError } = useNotificationHook()
  const [actionLoading, setActionLoading] = useState<PayrollAction | null>(null)
  const [editingRow, setEditingRow] = useState<PayrollRow | null>(null)
  const [isSaving, setIsSaving] = useState(false)

  const runAction = async (action: PayrollAction, request: () => Promise<{ data: { message: string } }>) => {
    setActionLoading(action)
    try {
      const response = await request()
      showSuccess(response.data.message)
      onReload()
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setActionLoading(null)
    }
  }

  const calculate = () => runAction('calculate', () => payrollService.calculate(month))
  const approve = () => runAction('approve', () => payrollService.approve(month))
  const markPaid = () => runAction('pay', () => payrollService.markPaid(month))

  const openEdit = (row: PayrollRow) => setEditingRow(row)
  const closeEdit = () => setEditingRow(null)

  const saveRow = async (payload: PayrollUpdateRequest) => {
    if (!editingRow) return false

    setIsSaving(true)
    try {
      const response = await payrollService.updateRow(editingRow.id, payload)
      showSuccess(response.data.message)
      setEditingRow(null)
      onReload()
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    } finally {
      setIsSaving(false)
    }
  }

  return {
    actionLoading,
    editingRow,
    isSaving,
    calculate,
    approve,
    markPaid,
    openEdit,
    closeEdit,
    saveRow
  }
}

export default usePayrollActions
