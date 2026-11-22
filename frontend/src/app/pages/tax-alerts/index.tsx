import { useCallback, useState } from 'react'
import { Alert, Button } from '@/shared/design-system'
import type { TaxAlert } from '@/shared/types/tax-alert.type'
import TaxAlertDetailPanel from './components/tax-alert-detail-panel'
import TaxAlertDismissDialog from './components/tax-alert-dismiss-dialog'
import TaxAlertFilters from './components/tax-alert-filters'
import TaxAlertHeader from './components/tax-alert-header'
import TaxAlertOverrideDialog from './components/tax-alert-override-dialog'
import TaxAlertStats from './components/tax-alert-stats'
import TaxAlertTable from './components/tax-alert-table'
import TaxScanStatus from './components/tax-scan-status'
import useTaxAlertActions from './hooks/use-tax-alert-actions'
import useTaxAlertList from './hooks/use-tax-alert-list'
import useTaxAlertStats from './hooks/use-tax-alert-stats'
import useTaxCategoryOptions from './hooks/use-tax-category-options'
import useTaxScan from './hooks/use-tax-scan'
import { DEFAULT_STATUS } from './tax-alert.constant'

/**
 * Cảnh báo thuế suất (Luồng 2): kế toán, chủ doanh nghiệp xem sản phẩm có mức thuế GTGT bị nghi sai,
 * xác nhận mức đề xuất, chọn mức khác hoặc bỏ qua; "Quét ngay" chạy lại việc đối chiếu cho toàn bộ sản phẩm.
 */
const TaxAlertsPage = () => {
  const list = useTaxAlertList()
  const { stats, isLoading: statsLoading } = useTaxAlertStats(list.reloadKey)
  const taxCategories = useTaxCategoryOptions()
  const [selected, setSelected] = useState<TaxAlert | null>(null)

  const { reload } = list
  const refresh = useCallback(() => {
    setSelected(null)
    reload()
  }, [reload])

  const actions = useTaxAlertActions({ onChanged: refresh })
  const scan = useTaxScan(reload)

  const viewingOpen = list.filters.status === DEFAULT_STATUS

  return (
    <div className='flex w-full min-w-0 flex-col gap-5'>
      <TaxAlertHeader
        isLoading={list.isLoading}
        isScanning={scan.isRunning}
        onReload={reload}
        onScan={() => void scan.start()}
      />

      <TaxScanStatus phase={scan.phase} job={scan.job} error={scan.error} onClose={scan.dismiss} />

      <TaxAlertStats
        stats={stats}
        isLoading={statsLoading}
        selected={viewingOpen ? list.filters.severity : undefined}
        onSelect={list.showOpen}
      />

      {list.loadError ? (
        <Alert
          tone='danger'
          title='Không tải được danh sách cảnh báo'
          actions={
            <Button size='sm' icon='reload' onClick={reload}>
              Thử lại
            </Button>
          }
        >
          {list.loadError}
        </Alert>
      ) : (
        <TaxAlertTable
          rows={list.items}
          total={list.total}
          page={list.page}
          pageSize={list.pageSize}
          isLoading={list.isLoading}
          hasFilters={list.hasFilters}
          categories={taxCategories.byId}
          busyId={actions.busyId}
          onOpen={setSelected}
          onConfirm={(alert) => void actions.handleConfirm(alert)}
          onDismiss={actions.openDismiss}
          onOverride={actions.openOverride}
          onPageChange={list.handlePageChange}
          onClearFilters={list.resetFilters}
          toolbar={
            <TaxAlertFilters
              filters={list.filters}
              hasFilters={list.hasFilters}
              onStatusChange={list.setStatus}
              onSeverityChange={list.setSeverity}
              onReset={list.resetFilters}
            />
          }
        />
      )}

      <TaxAlertDetailPanel
        alert={selected}
        categories={taxCategories.byId}
        busy={!!selected && actions.busyId === selected.id}
        onConfirm={(alert) => void actions.handleConfirm(alert)}
        onDismiss={actions.openDismiss}
        onOverride={actions.openOverride}
        onClose={() => setSelected(null)}
      />

      <TaxAlertDismissDialog
        alert={actions.dismissTarget}
        onClose={actions.closeDismiss}
        onSubmit={actions.handleDismiss}
      />
      <TaxAlertOverrideDialog
        alert={actions.overrideTarget}
        categories={taxCategories.categories}
        isLoading={taxCategories.isLoading}
        onClose={actions.closeOverride}
        onSubmit={actions.handleOverride}
      />
    </div>
  )
}

export default TaxAlertsPage
