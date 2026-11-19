import { useEffect, useState } from 'react'
import { Alert, Button, Dialog, Field, Pagination, Skeleton, Tag, Textarea, type Tone } from '@/shared/design-system'
import legalService from '@/shared/services/legal.service'
import type { LegalDocumentDetail, LegalVersionPreview } from '@/shared/types/legal.type'
import { RELATION_LABELS } from '../../legal.constant'
import { articleOf, formatDay, ingestWarnings, legalErrorMessage } from '../../legal.util'
import { ChunkCard } from '../legal-detail-panel/content-tab'

const PREVIEW_SIZE = 10
const DIFF_SHOWN = 12

interface LegalReviewDialogProps {
  doc: LegalDocumentDetail | null
  versionId: string | null
  onClose: () => void
  /** Sau khi công bố/từ chối: tải lại văn bản, danh sách, thẻ đếm */
  onDone: (message: string) => void
}

const DiffGroup = ({ label, tone, paths }: { label: string; tone: Tone; paths: string[] }) => {
  const [all, setAll] = useState(false)
  if (!paths.length) return null
  const shown = all ? paths : paths.slice(0, DIFF_SHOWN)
  return (
    <div className='flex flex-col gap-1.5'>
      <p className='text-text-secondary text-xs font-medium'>
        {label} ({paths.length})
      </p>
      <div className='flex flex-wrap gap-1'>
        {shown.map((p) => (
          <Tag key={p} tone={tone}>
            {p}
          </Tag>
        ))}
        {paths.length > DIFF_SHOWN && (
          <button type='button' className='text-text-link text-xs hover:underline' onClick={() => setAll(!all)}>
            {all ? 'Thu gọn' : `+${paths.length - DIFF_SHOWN} mục`}
          </button>
        )}
      </div>
    </div>
  )
}

/**
 * Duyệt bản nháp: báo cáo nạp, so sánh với bản đang dùng, quan hệ sẽ áp và xem trước nội dung.
 * Công bố gửi expected_active_version_id để không đè lên thay đổi của người khác (409 stale_active_version).
 */
const LegalReviewDialog = ({ doc, versionId, onClose, onDone }: LegalReviewDialogProps) => {
  const [preview, setPreview] = useState<LegalVersionPreview | null>(null)
  const [page, setPage] = useState(1)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState<'publish' | 'reject' | null>(null)
  const [rejecting, setRejecting] = useState(false)
  const [reason, setReason] = useState('')
  const open = !!doc && !!versionId

  useEffect(() => {
    setPage(1)
    setRejecting(false)
    setReason('')
    setError(null)
    setPreview(null)
  }, [doc?.document_id, versionId])

  useEffect(() => {
    if (!doc || !versionId) return
    let cancelled = false
    legalService
      .preview(doc.document_id, versionId, page, PREVIEW_SIZE)
      .then(({ data }) => !cancelled && setPreview(data))
      .catch((e) => !cancelled && setError(legalErrorMessage(e)))
    return () => {
      cancelled = true
    }
  }, [doc, versionId, page])

  if (!open) return null

  const act = async (kind: 'publish' | 'reject') => {
    setBusy(kind)
    setError(null)
    try {
      if (kind === 'publish') {
        await legalService.publish(doc.document_id, versionId, doc.active_version_id)
        onDone(`Đã công bố ${doc.document_number}. Trợ lý dùng văn bản này từ câu hỏi tiếp theo.`)
      } else {
        await legalService.reject(doc.document_id, versionId, reason.trim())
        onDone(`Đã từ chối bản nháp của ${doc.document_number}.`)
      }
    } catch (e) {
      setError(legalErrorMessage(e))
    } finally {
      setBusy(null)
    }
  }

  const report = preview?.ingest_report
  // Điều nào có sửa/mới so với bản đang dùng (diff theo đường dẫn "Điều 3 > Khoản 1-3")
  const changedArticles = new Set(preview?.diff.changed.map(articleOf))
  const addedArticles = new Set(preview?.against_version_id ? preview.diff.added.map(articleOf) : [])
  const markOf = (path: string): { label: string; tone: Tone } | undefined =>
    changedArticles.has(articleOf(path))
      ? { label: 'Có sửa', tone: 'warning' }
      : addedArticles.has(articleOf(path))
        ? { label: 'Mới', tone: 'success' }
        : undefined
  const warnings = ingestWarnings(report)
  const ready = preview?.review_status === 'in_review'
  const firstVersion = preview && !preview.against_version_id
  const stats = report
    ? [
        ['Điều', report.articles],
        ['Khoản', report.clauses],
        ['Phụ lục', report.appendices],
        ['Biểu mẫu', report.forms]
      ].filter(([, n]) => n)
    : []

  return (
    <Dialog
      open
      onClose={busy ? undefined : onClose}
      closeOnBackdrop={false}
      size='xl'
      icon='safety-certificate'
      title={`Duyệt ${preview ? `phiên bản ${preview.version_no}` : 'bản nháp'}: ${doc.document_number}`}
      description={doc.title}
      footer={
        rejecting ? (
          <>
            <Button onClick={() => setRejecting(false)} disabled={!!busy}>
              Quay lại
            </Button>
            <Button
              variant='danger'
              loading={busy === 'reject'}
              disabled={reason.trim().length < 5}
              onClick={() => void act('reject')}
            >
              Xác nhận từ chối
            </Button>
          </>
        ) : (
          <>
            <Button onClick={onClose} disabled={!!busy}>
              Đóng
            </Button>
            <Button
              variant='danger-ghost'
              icon='close-circle'
              disabled={!preview || !!busy}
              onClick={() => setRejecting(true)}
            >
              Từ chối
            </Button>
            <Button
              variant='primary'
              icon='check-circle'
              loading={busy === 'publish'}
              disabled={!ready || !!busy}
              onClick={() => void act('publish')}
            >
              Công bố
            </Button>
          </>
        )
      }
    >
      <div className='flex flex-col gap-5'>
        {error && <Alert tone='danger'>{error}</Alert>}
        {rejecting && (
          <Field
            label='Lý do từ chối'
            required
            htmlFor='legal-reject-reason'
            hint='Bản nháp và các đoạn đã tách sẽ bị xóa.'
          >
            <Textarea
              id='legal-reject-reason'
              rows={3}
              maxLength={500}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder='Vd. File thiếu phụ lục, tải lại bản đầy đủ'
            />
          </Field>
        )}
        {!preview ? (
          !error && (
            <div className='flex flex-col gap-3'>
              <Skeleton height={60} />
              <Skeleton height={200} />
            </div>
          )
        ) : (
          <>
            {preview.review_status === 'ingesting' && (
              <Alert tone='info' title='Bản nháp đang nạp'>
                Chưa duyệt được. Đóng hộp này, trang sẽ tự cập nhật khi nạp xong.
              </Alert>
            )}
            <section aria-label='Kết quả nạp' className='flex flex-col gap-2'>
              <h3 className='text-text-strong text-sm font-semibold'>Kết quả tách văn bản</h3>
              <div className='flex flex-wrap gap-2'>
                {stats.length ? (
                  stats.map(([label, n]) => (
                    <Tag key={String(label)} tone='info'>
                      {String(n)} {String(label)}
                    </Tag>
                  ))
                ) : (
                  <span className='text-text-muted text-sm'>Không có số liệu.</span>
                )}
              </div>
              {warnings.map((w) => (
                <Alert key={w} tone='warning'>
                  {w}
                </Alert>
              ))}
            </section>
            <section aria-label='So sánh' className='flex flex-col gap-2'>
              <h3 className='text-text-strong text-sm font-semibold'>
                {firstVersion ? 'Văn bản mới' : 'So với phiên bản đang dùng'}
              </h3>
              {firstVersion ? (
                <p className='text-text-secondary text-sm'>
                  Lần đầu đưa vào kho: {preview.diff.added.length} Điều, Khoản sẽ được trợ lý dùng sau khi công bố.
                </p>
              ) : preview.diff.added.length + preview.diff.changed.length + preview.diff.removed.length === 0 ? (
                <p className='text-text-secondary text-sm'>Nội dung không khác phiên bản đang dùng.</p>
              ) : (
                <>
                  <DiffGroup label='Sửa' tone='warning' paths={preview.diff.changed} />
                  <DiffGroup label='Thêm' tone='success' paths={preview.diff.added} />
                  <DiffGroup label='Bỏ' tone='danger' paths={preview.diff.removed} />
                </>
              )}
            </section>
            {preview.pending_relations.length > 0 && (
              <section aria-label='Quan hệ sẽ áp' className='flex flex-col gap-2'>
                <h3 className='text-text-strong text-sm font-semibold'>Khi công bố sẽ áp</h3>
                <ul className='text-text-body flex list-disc flex-col gap-1 pl-5 text-sm'>
                  {preview.pending_relations.map((r, i) => (
                    <li key={i}>
                      {RELATION_LABELS[r.relation_type].outgoing}{' '}
                      <span className='sb-num font-semibold'>{r.target_document_number ?? r.target_document_id}</span>
                      {r.effective_from ? ` từ ${formatDay(r.effective_from)}` : ''}
                    </li>
                  ))}
                </ul>
              </section>
            )}
            <section aria-label='Xem trước nội dung' className='flex flex-col gap-2'>
              <h3 className='text-text-strong text-sm font-semibold'>Xem trước nội dung</h3>
              <div className='flex flex-col gap-2'>
                {preview.structure.items.map((c) => (
                  <ChunkCard key={c.chunk_id} chunk={c} hideStatus mark={markOf(c.structure_path)} />
                ))}
              </div>
              {preview.structure.total > PREVIEW_SIZE && (
                <Pagination
                  page={page}
                  pageSize={PREVIEW_SIZE}
                  total={preview.structure.total}
                  unit='đoạn'
                  onChange={setPage}
                />
              )}
            </section>
          </>
        )}
      </div>
    </Dialog>
  )
}

export default LegalReviewDialog
