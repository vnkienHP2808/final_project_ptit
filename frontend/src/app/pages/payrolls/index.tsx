import { Alert, Button } from '@/shared/design-system'
import PayrollEditModal from './components/payroll-edit-modal'
import PayrollHeader from './components/payroll-header'
import PayrollStats from './components/payroll-stats'
import PayrollTable from './components/payroll-table'
import PayrollToolbar from './components/payroll-toolbar'
import usePayrollActions from './hooks/use-payroll-actions'
import usePayrollTable from './hooks/use-payroll-table'
import { isFutureMonth } from './payroll.util'

const PayrollsPage = () => {
  const payrollTable = usePayrollTable()
  const payrollActions = usePayrollActions({ month: payrollTable.monthStr, onReload: payrollTable.reload })

  const rows = payrollTable.table?.rows ?? []
  const notes = payrollTable.table?.notes ?? []
  const isLocked = payrollTable.table?.locked ?? false

  return (
    <div className='mx-auto flex max-w-7xl flex-col gap-5'>
      <PayrollHeader month={payrollTable.month} stage={payrollTable.stage} onMonthChange={payrollTable.setMonth} />

      <PayrollStats table={payrollTable.table} stage={payrollTable.stage} isLoading={payrollTable.isLoading} />

      {payrollTable.loadError ? (
        <Alert
          tone='danger'
          title='Không tải được bảng lương'
          actions={
            <Button size='sm' icon='reload' onClick={payrollTable.reload}>
              Thử lại
            </Button>
          }
        >
          {payrollTable.loadError}
        </Alert>
      ) : (
        <>
          <PayrollToolbar
            stage={payrollTable.stage}
            rowCount={rows.length}
            isLocked={isLocked}
            isFuture={isFutureMonth(payrollTable.monthStr)}
            actionLoading={payrollActions.actionLoading}
            onCalculate={payrollActions.calculate}
            onApprove={payrollActions.approve}
            onPay={payrollActions.markPaid}
            onReload={payrollTable.reload}
          />

          {notes.length > 0 && (
            <Alert tone='warning' title='Lưu ý khi tính lương'>
              <ul className='list-disc space-y-1 pl-4 text-sm'>
                {notes.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </Alert>
          )}

          <PayrollTable data={rows} isLoading={payrollTable.isLoading} onEdit={payrollActions.openEdit} />
        </>
      )}

      <PayrollEditModal
        row={payrollActions.editingRow}
        isSaving={payrollActions.isSaving}
        onCancel={payrollActions.closeEdit}
        onSubmit={payrollActions.saveRow}
      />
    </div>
  )
}

export default PayrollsPage
