import { useEffect, useRef, useState } from 'react'
import { Alert, Input, Pagination, Skeleton, StateView, Tag, type Tone } from '@/shared/design-system'
import legalService from '@/shared/services/legal.service'
import type { LegalChunkView, LegalDocumentDetail } from '@/shared/types/legal.type'
import { CHUNK_STATUS_LABELS } from '../../legal.constant'
import { legalErrorMessage } from '../../legal.util'

const PAGE_SIZE = 20
const FILTER_DEBOUNCE_MS = 400

interface ContentTabProps {
  doc: LegalDocumentDetail
  /** Đoạn được trích dẫn (mở từ Trợ lý): hiện riêng ở đầu, kể cả khi là đoạn cũ */
  focusChunkId?: string | null
}

interface ChunkCardProps {
  chunk: LegalChunkView
  focused?: boolean
  /** Hộp duyệt: đánh dấu Điều có sửa/mới thay cho nhãn "Bản nháp" (mọi đoạn ở đó đều là nháp) */
  mark?: { label: string; tone: Tone }
  hideStatus?: boolean
}

export const ChunkCard = ({ chunk, focused = false, mark, hideStatus = false }: ChunkCardProps) => (
  <article
    id={`chunk-${chunk.chunk_id}`}
    className={`rounded-lg border px-3 py-2.5 ${
      focused ? 'border-border-focus bg-surface-selected' : 'border-border-subtle bg-surface-card'
    }`}
  >
    <header className='mb-1 flex flex-wrap items-center gap-2'>
      <h4 className='text-text-strong text-sm font-semibold'>{chunk.structure_path}</h4>
      {mark && <Tag tone={mark.tone}>{mark.label}</Tag>}
      {!hideStatus && chunk.status !== 'active' && (
        <Tag tone={chunk.status === 'staged' ? 'attention' : 'neutral'}>{CHUNK_STATUS_LABELS[chunk.status]}</Tag>
      )}
    </header>
    <p className='text-text-body text-sm leading-relaxed whitespace-pre-wrap'>{chunk.content}</p>
  </article>
)

/** Nội dung văn bản theo Điều/Khoản (các đoạn trợ lý đang dùng), lọc theo đường dẫn "Điều 5" */
const ContentTab = ({ doc, focusChunkId }: ContentTabProps) => {
  const published = !!doc.active_version_id
  const [path, setPath] = useState('')
  const [appliedPath, setAppliedPath] = useState('')
  const [page, setPage] = useState(1)
  const [items, setItems] = useState<LegalChunkView[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [focused, setFocused] = useState<LegalChunkView | null>(null)
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)

  useEffect(() => {
    if (!published) return
    let cancelled = false
    setLoading(true)
    legalService
      .chunks(doc.document_id, {
        status: 'active',
        reading: true,
        structure_path: appliedPath || undefined,
        page,
        size: PAGE_SIZE
      })
      .then(({ data }) => {
        if (cancelled) return
        setItems(data.items)
        setTotal(data.total)
        setError(null)
      })
      .catch((e) => !cancelled && setError(legalErrorMessage(e)))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [doc.document_id, published, appliedPath, page])

  useEffect(() => {
    if (!focusChunkId) {
      setFocused(null)
      return
    }
    let cancelled = false
    legalService
      .chunks(doc.document_id, { chunk_id: focusChunkId, size: 1 })
      .then(({ data }) => !cancelled && setFocused(data.items[0] ?? null))
      .catch(() => !cancelled && setFocused(null))
    return () => {
      cancelled = true
    }
  }, [doc.document_id, focusChunkId])

  useEffect(() => () => clearTimeout(timer.current), [])

  if (!published)
    return (
      <StateView
        compact
        kind='empty'
        title='Văn bản chưa được công bố'
        description='Nội dung bản nháp xem trong "Duyệt bản nháp". Trợ lý chưa dùng văn bản này.'
      />
    )

  const onFilter = (value: string) => {
    setPath(value)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => {
      setAppliedPath(value.trim())
      setPage(1)
    }, FILTER_DEBOUNCE_MS)
  }

  return (
    <div className='flex flex-col gap-3'>
      {focused && (
        <section aria-label='Đoạn được trích dẫn' className='flex flex-col gap-2'>
          <h3 className='text-text-strong text-sm font-semibold'>Đoạn được trích dẫn</h3>
          <ChunkCard chunk={focused} focused />
          {focused.status !== 'active' && (
            <Alert tone='warning' title='Đoạn này không còn được dùng'>
              {focused.replaced_by?.documents?.length
                ? `Đã được thay bởi: ${focused.replaced_by.documents
                    .map((d) => String(d.document_number ?? d.title ?? ''))
                    .filter(Boolean)
                    .join(', ')}.`
                : 'Văn bản đã có phiên bản mới; xem nội dung đang dùng bên dưới.'}
            </Alert>
          )}
        </section>
      )}
      <Input
        aria-label='Lọc theo Điều'
        icon='search'
        placeholder='Lọc theo Điều, Khoản, vd. Điều 5'
        value={path}
        onChange={(e) => onFilter(e.target.value)}
        clearable
        onClear={() => onFilter('')}
      />
      {error ? (
        <Alert tone='danger' title='Không tải được nội dung'>
          {error}
        </Alert>
      ) : loading ? (
        <div className='flex flex-col gap-2'>
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} height={72} />
          ))}
        </div>
      ) : items.length === 0 ? (
        <StateView
          compact
          kind='no-results'
          title='Không có đoạn nào khớp'
          description='Thử gõ "Điều 1" hoặc để trống.'
        />
      ) : (
        <>
          <div className='flex flex-col gap-2'>
            {items.map((c) => (
              <ChunkCard key={c.chunk_id} chunk={c} focused={c.chunk_id === focusChunkId} />
            ))}
          </div>
          {total > PAGE_SIZE && (
            <Pagination page={page} pageSize={PAGE_SIZE} total={total} unit='đoạn' onChange={setPage} />
          )}
        </>
      )}
    </div>
  )
}

export default ContentTab
