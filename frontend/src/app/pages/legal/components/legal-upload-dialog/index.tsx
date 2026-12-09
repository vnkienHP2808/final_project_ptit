import { useEffect, useState } from 'react'
import dayjs from 'dayjs'
import { Alert, Button, DatePicker, Dialog, Field, FileUpload, IconButton, Input, Select } from '@/shared/design-system'
import legalService from '@/shared/services/legal.service'
import type { LegalDocumentDetail, LegalRelationType } from '@/shared/types/legal.type'
import { MAX_LEGAL_FILE_MB, RELATION_LABELS } from '../../legal.constant'
import { legalErrorMessage } from '../../legal.util'
import LegalMetadataFields from '../legal-metadata-fields'
import { EMPTY_METADATA, metadataErrors, type LegalMetadataValues } from '../../legal-metadata'

const ACCEPT = '.pdf,.docx,.html,.htm'

interface RelationRow {
  key: number
  relation_type: LegalRelationType
  target: string
  effective_from: string
}

const RELATION_OPTIONS = (Object.keys(RELATION_LABELS) as LegalRelationType[]).map((t) => ({
  value: t,
  label: RELATION_LABELS[t].outgoing
}))

const relationError = (r: RelationRow) => {
  if (!r.target.trim()) return 'Nhập số hiệu văn bản bị tác động'
  if (r.relation_type === 'replaces' && !r.effective_from) return 'Thay thế cần ngày áp dụng'
  return null
}

const fromDoc = (doc: LegalDocumentDetail): LegalMetadataValues => ({
  document_number: doc.document_number,
  title: doc.title,
  document_type: doc.document_type,
  issuer: doc.issuer ?? '',
  issued_date: doc.issued_date ?? '',
  effective_from: doc.effective_from ?? '',
  effective_to: doc.effective_to ?? '',
  tax_types: doc.tax_types
})

interface LegalUploadDialogProps {
  open: boolean
  /** Có = tải phiên bản mới cho văn bản này; không = văn bản mới */
  target: LegalDocumentDetail | null
  /** Văn bản mới điền sẵn vài trường (vd. từ đề xuất bổ sung: số hiệu, tên) */
  prefill?: Partial<LegalMetadataValues> | null
  onClose: () => void
  onUploaded: (documentId: string) => void
}

/**
 * Tải văn bản (hoặc phiên bản mới) lên: AI xếp hàng nạp rồi để ở trạng thái "Chờ duyệt".
 * Trợ lý chưa dùng cho tới khi người duyệt công bố.
 */
const LegalUploadDialog = ({ open, target, prefill, onClose, onUploaded }: LegalUploadDialogProps) => {
  const [files, setFiles] = useState<File[]>([])
  const [meta, setMeta] = useState<LegalMetadataValues>(EMPTY_METADATA)
  const [relations, setRelations] = useState<RelationRow[]>([])
  const [submitted, setSubmitted] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!open) return
    setFiles([])
    setMeta(target ? fromDoc(target) : { ...EMPTY_METADATA, ...prefill })
    setRelations([])
    setSubmitted(false)
    setError(null)
  }, [open, target, prefill])

  const invalid =
    !files.length || Object.keys(metadataErrors(meta)).length > 0 || relations.some((r) => relationError(r))

  const submit = async () => {
    setSubmitted(true)
    if (invalid) return
    setBusy(true)
    setError(null)
    const form = {
      file: files[0],
      ...meta,
      relations: relations.map((r) => ({
        relation_type: r.relation_type,
        target_document_number: r.target.trim(),
        effective_from: r.effective_from || null
      }))
    }
    try {
      const { data } = target
        ? await legalService.uploadVersion(target.document_id, form)
        : await legalService.upload(form)
      onUploaded(data.document_id)
    } catch (e) {
      setError(legalErrorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  const setRow = (key: number, change: Partial<RelationRow>) =>
    setRelations((rows) => rows.map((r) => (r.key === key ? { ...r, ...change } : r)))

  return (
    <Dialog
      open={open}
      onClose={busy ? undefined : onClose}
      closeOnBackdrop={false}
      size='lg'
      icon='upload'
      title={target ? `Tải phiên bản mới: ${target.document_number}` : 'Tải văn bản lên'}
      description='File được tách Điều, Khoản rồi chờ duyệt. Trợ lý chỉ dùng sau khi công bố.'
      footer={
        <>
          <Button onClick={onClose} disabled={busy}>
            Hủy
          </Button>
          <Button variant='primary' icon='upload' loading={busy} onClick={() => void submit()}>
            Tải lên
          </Button>
        </>
      }
    >
      <div className='flex flex-col gap-4'>
        {error && <Alert tone='danger'>{error}</Alert>}
        <Field
          label='File văn bản'
          required
          error={submitted && !files.length ? 'Chọn file .pdf, .docx hoặc .html' : undefined}
        >
          <FileUpload
            accept={ACCEPT}
            maxSizeMb={MAX_LEGAL_FILE_MB}
            files={files}
            onChange={(f) => setFiles(f.slice(-1))}
            hint={`PDF, Word (.docx) hoặc HTML, tối đa ${MAX_LEGAL_FILE_MB} MB. Nên dùng bản có cấu trúc Điều, Khoản rõ ràng.`}
          />
        </Field>
        <LegalMetadataFields
          idPrefix='legal-upload'
          value={meta}
          onChange={setMeta}
          showErrors={submitted}
          lockNumber={!!target}
        />
        <section aria-label='Văn bản bị tác động' className='flex flex-col gap-2'>
          <div className='flex items-center justify-between gap-2'>
            <h3 className='text-text-strong text-sm font-semibold'>Văn bản này thay thế, sửa đổi hoặc bãi bỏ</h3>
            <Button
              size='sm'
              variant='ghost'
              icon='plus'
              onClick={() =>
                setRelations((rows) => [
                  ...rows,
                  { key: Date.now(), relation_type: 'replaces', target: '', effective_from: '' }
                ])
              }
            >
              Thêm
            </Button>
          </div>
          {relations.length === 0 && (
            <p className='text-text-muted text-xs'>
              Không bắt buộc. Khi công bố, văn bản bị thay thế hoặc bãi bỏ sẽ tự chuyển trạng thái từ ngày áp dụng.
            </p>
          )}
          {relations.map((r) => {
            const err = submitted ? relationError(r) : null
            return (
              <div key={r.key} className='flex flex-wrap items-start gap-2'>
                <Select
                  aria-label='Loại tác động'
                  className='w-[170px]'
                  value={r.relation_type}
                  options={RELATION_OPTIONS}
                  onChange={(e) => setRow(r.key, { relation_type: e.target.value as LegalRelationType })}
                />
                <Field error={err ?? undefined} className='min-w-[200px] flex-1'>
                  <Input
                    aria-label='Số hiệu văn bản bị tác động'
                    placeholder='Số hiệu, vd. 219/2013/TT-BTC'
                    value={r.target}
                    error={!!err}
                    onChange={(e) => setRow(r.key, { target: e.target.value })}
                  />
                </Field>
                <div className='w-[160px]'>
                  <DatePicker
                    aria-label='Áp dụng từ ngày'
                    placeholder='Áp dụng từ'
                    value={r.effective_from ? dayjs(r.effective_from) : null}
                    onChange={(d) => setRow(r.key, { effective_from: d ? d.format('YYYY-MM-DD') : '' })}
                  />
                </div>
                <IconButton
                  icon='delete'
                  label='Bỏ dòng này'
                  variant='danger-ghost'
                  onClick={() => setRelations((rows) => rows.filter((x) => x.key !== r.key))}
                />
              </div>
            )
          })}
        </section>
      </div>
    </Dialog>
  )
}

export default LegalUploadDialog
