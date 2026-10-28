import { Alert, Button } from 'antd'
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
          type='error'
          showIcon
          message='Không tải được bảng lương'
          description={payrollTable.loadError}
          action={
            <Button size='small' onClick={payrollTable.reload}>
              Thử lại
            </Button>
          }
        />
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
            <Alert
              type='warning'
              showIcon
              message='Lưu ý khi tính lương'
              description={
                <ul className='!mb-0 list-disc space-y-1 pl-4 text-sm'>
                  {notes.map((note) => (
                    <li key={note}>{note}</li>
                  ))}
                </ul>
              }
            />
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
