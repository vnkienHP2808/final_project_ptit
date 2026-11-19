import type { ReactNode } from 'react'
import { Badge, Button, Card, DataTable, Pagination, StateView, Tag, type DataColumn } from '@/shared/design-system'
import type { LegalDocumentSummary } from '@/shared/types/legal.type'
import { documentTypeLabel, taxTypeLabel, validityText } from '../../legal.util'
import { LegalStatusBadge } from '../legal-status-badge'

interface LegalTableProps {
  rows: LegalDocumentSummary[]
  total: number
  page: number
  pageSize: number
  isLoading: boolean
  hasFilters: boolean
  canWrite: boolean
  selectedId: string | null
  toolbar?: ReactNode
  onOpen: (doc: LegalDocumentSummary) => void
  onPageChange: (page: number, pageSize: number) => void
  onClearFilters: () => void
  onUpload: () => void
}

const MAX_TAX_TAGS = 3

const LegalTable = ({
  rows,
  total,
  page,
  pageSize,
  isLoading,
  hasFilters,
  canWrite,
  selectedId,
  toolbar,
  onOpen,
  onPageChange,
  onClearFilters,
  onUpload
}: LegalTableProps) => {
  const columns: DataColumn<LegalDocumentSummary>[] = [
    {
      key: 'document',
      title: 'Văn bản',
      render: (d) => (
        <div className={`min-w-0 ${d.document_id === selectedId ? 'text-text-link' : ''}`}>
          <div className='text-text-strong sb-num text-sm font-semibold'>{d.document_number}</div>
          <div className='text-text-secondary line-clamp-2 text-xs' title={d.title}>
            {d.title}
          </div>
        </div>
      )
    },
    {
      key: 'type',
      title: 'Loại',
      width: 120,
      render: (d) => <span className='text-text-body text-sm'>{documentTypeLabel(d.document_type)}</span>
    },
    {
      key: 'tax',
      title: 'Loại thuế',
      width: 170,
      render: (d) => (
        <div className='flex flex-wrap gap-1'>
          {d.tax_types.slice(0, MAX_TAX_TAGS).map((t) => (
            <Tag key={t}>{taxTypeLabel(t)}</Tag>
          ))}
          {d.tax_types.length > MAX_TAX_TAGS && <Tag>+{d.tax_types.length - MAX_TAX_TAGS}</Tag>}
        </div>
      )
    },
    {
      key: 'validity',
      title: 'Hiệu lực',
      width: 150,
      render: (d) => (
        <span className='text-text-secondary sb-num text-xs'>
          {validityText(d.effective_from, d.effective_to) ?? '—'}
        </span>
      )
    },
    {
      key: 'status',
      title: 'Trạng thái',
      width: 160,
      render: (d) => (
        <div className='flex flex-col items-start gap-1'>
          <LegalStatusBadge status={d.effective_status} />
          {d.pending_version && d.status !== 'pending' && d.status !== 'in_review' && (
            <Badge tone='attention' size='sm' dot>
              Có bản mới chờ duyệt
            </Badge>
          )}
        </div>
      )
    },
    {
      key: 'chunks',
      title: 'Số đoạn',
      width: 80,
      align: 'num',
      render: (d) => <span className='sb-num text-sm'>{d.chunk_count.toLocaleString('vi-VN')}</span>
    }
  ]

  return (
    <Card
      flush
      icon='book'
      title={
        <span className='inline-flex items-center gap-2'>
          Văn bản trong kho
          <Tag tone='info'>{total.toLocaleString('vi-VN')}</Tag>
        </span>
      }
    >
      {toolbar}
      <DataTable<LegalDocumentSummary>
        layout='fit'
        rowKey='document_id'
        columns={columns}
        rows={rows}
        loading={isLoading}
        onRowClick={onOpen}
        empty={
          <StateView
            compact
            kind={hasFilters ? 'no-results' : 'empty'}
            title={hasFilters ? 'Không có văn bản phù hợp' : 'Kho luật chưa có văn bản nào'}
            actions={
              hasFilters ? (
                <Button size='sm' onClick={onClearFilters}>
                  Xóa bộ lọc
                </Button>
              ) : canWrite ? (
                <Button size='sm' variant='primary' icon='upload' onClick={onUpload}>
                  Tải văn bản đầu tiên
                </Button>
              ) : undefined
            }
          />
        }
      />
      <div className='border-border-subtle border-t px-[18px] py-3'>
        <Pagination
          page={page}
          pageSize={pageSize}
          total={total}
          unit='văn bản'
          onChange={(next) => onPageChange(next, pageSize)}
          onPageSizeChange={(size) => onPageChange(1, size)}
        />
      </div>
    </Card>
  )
}

export default LegalTable
