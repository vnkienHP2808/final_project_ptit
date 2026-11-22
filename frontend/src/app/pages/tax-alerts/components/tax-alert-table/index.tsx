import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Button, Card, DataTable, DateText, Pagination, StateView, Tag, type DataColumn } from '@/shared/design-system'
import type { TaxAlert } from '@/shared/types/tax-alert.type'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import { SOURCE_LABELS } from '../../tax-alert.constant'
import { productLabel, ruleLabel } from '../../tax-alert.util'
import { AlertStatusBadge, SeverityBadge } from '../tax-alert-badges'
import TaxAlertActions from '../tax-alert-actions'
import TaxRateCell from '../tax-rate-cell'

interface TaxAlertTableProps {
  rows: TaxAlert[]
  total: number
  page: number
  pageSize: number
  isLoading: boolean
  hasFilters: boolean
  categories: Map<number, TaxCategory>
  /** Cảnh báo đang gửi câu trả lời: khóa nút của dòng đó */
  busyId: string | null
  toolbar?: ReactNode
  onOpen: (alert: TaxAlert) => void
  onConfirm: (alert: TaxAlert) => void
  onDismiss: (alert: TaxAlert) => void
  onOverride: (alert: TaxAlert) => void
  onPageChange: (page: number, pageSize: number) => void
  onClearFilters: () => void
}

const TaxAlertTable = ({
  rows,
  total,
  page,
  pageSize,
  isLoading,
  hasFilters,
  categories,
  busyId,
  toolbar,
  onOpen,
  onConfirm,
  onDismiss,
  onOverride,
  onPageChange,
  onClearFilters
}: TaxAlertTableProps) => {
  const columns: DataColumn<TaxAlert>[] = [
    {
      key: 'product',
      title: 'Sản phẩm',
      width: 220,
      render: (alert) => (
        <div className='min-w-0'>
          <Link className='text-text-link sb-table__primary hover:underline' to={`/products/${alert.product_id}`}>
            {productLabel(alert)}
          </Link>
          <div className='sb-table__secondary truncate'>{alert.category || 'Chưa có nhóm hàng'}</div>
        </div>
      )
    },
    {
      key: 'rate',
      title: 'Mức hiện tại → đề xuất',
      width: 240,
      render: (alert) => <TaxRateCell alert={alert} categories={categories} />
    },
    {
      key: 'severity',
      title: 'Mức độ',
      width: 120,
      render: (alert) => <SeverityBadge severity={alert.severity} />
    },
    {
      key: 'source',
      title: 'Nguồn',
      width: 170,
      render: (alert) => (
        <div className='flex min-w-0 flex-col gap-0.5'>
          <Tag tone={alert.source === 'llm' ? 'ai' : 'neutral'}>{SOURCE_LABELS[alert.source] ?? alert.source}</Tag>
          {alert.rule_code && <span className='text-text-muted truncate text-xs'>{ruleLabel(alert.rule_code)}</span>}
        </div>
      )
    },
    {
      key: 'detected',
      title: 'Phát hiện gần nhất',
      width: 140,
      render: (alert) => <DateText value={alert.last_detected_at} mode='datetime' className='text-sm' />
    },
    {
      key: 'status',
      title: 'Trạng thái',
      width: 140,
      render: (alert) => <AlertStatusBadge status={alert.status} />
    },
    {
      key: 'actions',
      title: 'Thao tác',
      width: 300,
      align: 'right',
      render: (alert) =>
        alert.status === 'open' ? (
          <TaxAlertActions
            alert={alert}
            busy={busyId === alert.id}
            onConfirm={onConfirm}
            onDismiss={onDismiss}
            onOverride={onOverride}
          />
        ) : (
          <span className='text-text-muted text-xs'>
            {alert.resolved_at ? <DateText value={alert.resolved_at} mode='datetime' /> : '—'}
          </span>
        )
    }
  ]

  return (
    <Card
      flush
      icon='warning'
      title={
        <span className='inline-flex items-center gap-2'>
          Danh sách cảnh báo
          <Tag tone='info'>{total.toLocaleString('vi-VN')}</Tag>
        </span>
      }
    >
      {toolbar}
      <DataTable<TaxAlert>
        layout='fit'
        rowKey='id'
        columns={columns}
        rows={rows}
        loading={isLoading}
        onRowClick={onOpen}
        empty={
          <StateView
            compact
            kind={hasFilters ? 'no-results' : 'empty'}
            title={hasFilters ? 'Không có cảnh báo phù hợp' : 'Không có cảnh báo nào chờ xử lý'}
            description={hasFilters ? undefined : 'Bấm "Quét ngay" để kiểm tra lại thuế suất của toàn bộ sản phẩm.'}
            actions={
              hasFilters && (
                <Button size='sm' onClick={onClearFilters}>
                  Xóa bộ lọc
                </Button>
              )
            }
          />
        }
      />
      <div className='border-border-subtle border-t px-[18px] py-3'>
        <Pagination
          page={page}
          pageSize={pageSize}
          total={total}
          unit='cảnh báo'
          onChange={(next) => onPageChange(next, pageSize)}
          onPageSizeChange={(size) => onPageChange(1, size)}
        />
      </div>
    </Card>
  )
}

export default TaxAlertTable
