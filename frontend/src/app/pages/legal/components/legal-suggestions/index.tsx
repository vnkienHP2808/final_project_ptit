import { useCallback, useEffect, useState } from 'react'
import {
  Alert,
  Button,
  Card,
  DataTable,
  Icon,
  Pagination,
  StateView,
  Tabs,
  Tag,
  useToast,
  type DataColumn
} from '@/shared/design-system'
import legalService from '@/shared/services/legal.service'
import type { CorpusSuggestion, CorpusSuggestionStatus } from '@/shared/types/legal.type'
import { formatDay, legalErrorMessage } from '../../legal.util'
import LegalReasonDialog, { type ReasonRequest } from '../legal-reason-dialog'

const PAGE_SIZE = 20

const STATUS_TABS: { value: CorpusSuggestionStatus; label: string }[] = [
  { value: 'open', label: 'Chờ xử lý' },
  { value: 'ingested', label: 'Đã nạp' },
  { value: 'dismissed', label: 'Đã bỏ qua' }
]

interface LegalSuggestionsProps {
  /** Mở form tải lên điền sẵn số hiệu, tên của đề xuất */
  onUpload: (suggestion: CorpusSuggestion) => void
  /** Đổi giá trị thì tải lại (vd. sau khi tải văn bản lên từ một đề xuất) */
  reloadKey?: number
}

/**
 * Đề xuất bổ sung kho (spec 2026-11-20-web-search §4.6): văn bản trợ lý gặp khi tìm trên các trang được phép mà kho
 * chưa có, xếp theo số lần gặp. Người duyệt mở nguồn, tải văn bản lên, đánh dấu đã nạp hoặc bỏ qua.
 */
const LegalSuggestions = ({ onUpload, reloadKey = 0 }: LegalSuggestionsProps) => {
  const toast = useToast()
  const [status, setStatus] = useState<CorpusSuggestionStatus>('open')
  const [page, setPage] = useState(1)
  const [rows, setRows] = useState<CorpusSuggestion[]>([])
  const [total, setTotal] = useState(0)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [reasonRequest, setReasonRequest] = useState<ReasonRequest | null>(null)
  const [tick, setTick] = useState(0)

  useEffect(() => {
    let cancelled = false
    setIsLoading(true)
    setError(null)
    legalService
      .suggestions(status, page, PAGE_SIZE)
      .then(({ data }) => {
        if (cancelled) return
        setRows(data.items)
        setTotal(data.total)
      })
      .catch((e) => !cancelled && setError(legalErrorMessage(e)))
      .finally(() => !cancelled && setIsLoading(false))
    return () => {
      cancelled = true
    }
  }, [status, page, reloadKey, tick])

  const reload = useCallback(() => setTick((t) => t + 1), [])

  const close = async (s: CorpusSuggestion, next: 'ingested' | 'dismissed', note?: string) => {
    setBusyId(s.id)
    try {
      await legalService.closeSuggestion(s.id, next, note)
      toast.success(next === 'ingested' ? `Đã đánh dấu đã nạp ${s.document_number}` : `Đã bỏ qua ${s.document_number}`)
      reload()
      return true
    } catch (e) {
      toast.danger(legalErrorMessage(e))
      return false
    } finally {
      setBusyId(null)
    }
  }

  const columns: DataColumn<CorpusSuggestion>[] = [
    {
      key: 'document',
      title: 'Văn bản',
      render: (s) => (
        <div className='min-w-0'>
          <div className='text-text-strong sb-num text-sm font-semibold'>{s.document_number}</div>
          <div className='text-text-secondary line-clamp-2 text-xs' title={s.title}>
            {s.title}
          </div>
        </div>
      )
    },
    {
      key: 'source',
      title: 'Nguồn',
      width: 190,
      render: (s) => (
        <div className='flex flex-col items-start gap-1 text-xs'>
          <a
            href={s.url}
            target='_blank'
            rel='noopener noreferrer'
            className='text-text-link inline-flex items-center gap-1 hover:underline'
            title={s.url}
          >
            Mở nguồn: {s.domain}
            <Icon name='link' size={11} />
          </a>
          {s.kind === 'secondary' && <Tag>Trang tổng hợp</Tag>}
        </div>
      )
    },
    {
      key: 'seen',
      title: 'Số lần gặp',
      width: 100,
      align: 'num',
      render: (s) => <span className='sb-num text-sm'>{s.seen_count.toLocaleString('vi-VN')}</span>
    },
    {
      key: 'last',
      title: 'Lần cuối',
      width: 110,
      render: (s) => <span className='text-text-secondary sb-num text-xs'>{formatDay(s.last_seen_at)}</span>
    },
    {
      key: 'actions',
      title: '',
      width: status === 'open' ? 290 : 160,
      render: (s) =>
        status === 'open' ? (
          <div className='flex flex-wrap justify-end gap-1.5'>
            <Button size='sm' variant='primary' icon='upload' onClick={() => onUpload(s)}>
              Tải văn bản lên
            </Button>
            <Button size='sm' loading={busyId === s.id} onClick={() => void close(s, 'ingested')}>
              Đã nạp
            </Button>
            <Button
              size='sm'
              variant='ghost'
              disabled={busyId === s.id}
              onClick={() =>
                setReasonRequest({
                  title: `Bỏ qua ${s.document_number}?`,
                  description: 'Trợ lý gặp lại văn bản này cũng không đề xuất nữa.',
                  confirmText: 'Bỏ qua',
                  icon: 'stop',
                  optional: true,
                  onConfirm: (note) => close(s, 'dismissed', note)
                })
              }
            >
              Bỏ qua
            </Button>
          </div>
        ) : (
          <span className='text-text-secondary text-xs' title={s.note ?? undefined}>
            {formatDay(s.handled_at) ?? ''}
            {s.note ? ` · ${s.note}` : ''}
          </span>
        )
    }
  ]

  return (
    <Card
      flush
      icon='file-search'
      title={
        <span className='inline-flex items-center gap-2'>
          Đề xuất bổ sung
          <Tag tone='info'>{total.toLocaleString('vi-VN')}</Tag>
        </span>
      }
    >
      <div className='flex flex-col gap-2 px-[18px] pt-3'>
        <p className='text-text-secondary text-xs'>
          Văn bản trợ lý gặp khi tìm trên các trang được phép mà kho chưa có. Nguồn web chưa được đối chiếu: kiểm tra
          văn bản gốc trước khi tải lên.
        </p>
        <Tabs
          tabs={STATUS_TABS}
          value={status}
          onChange={(v) => {
            setStatus(v as CorpusSuggestionStatus)
            setPage(1)
          }}
        />
      </div>
      {error ? (
        <div className='p-[18px]'>
          <Alert
            tone='danger'
            title='Không tải được đề xuất'
            actions={
              <Button size='sm' icon='reload' onClick={reload}>
                Thử lại
              </Button>
            }
          >
            {error}
          </Alert>
        </div>
      ) : (
        <DataTable<CorpusSuggestion>
          layout='fit'
          rowKey='id'
          columns={columns}
          rows={rows}
          loading={isLoading}
          empty={
            <StateView
              compact
              kind='empty'
              title={status === 'open' ? 'Chưa có đề xuất nào' : 'Không có đề xuất ở trạng thái này'}
            />
          }
        />
      )}
      <div className='border-border-subtle border-t px-[18px] py-3'>
        <Pagination page={page} pageSize={PAGE_SIZE} total={total} unit='đề xuất' onChange={setPage} />
      </div>
      <LegalReasonDialog request={reasonRequest} onClose={() => setReasonRequest(null)} />
    </Card>
  )
}

export default LegalSuggestions
