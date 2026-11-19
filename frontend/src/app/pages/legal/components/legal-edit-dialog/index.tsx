import { useEffect, useState } from 'react'
import { Alert, Button, Dialog, Field, Textarea } from '@/shared/design-system'
import legalService from '@/shared/services/legal.service'
import type { LegalDocumentDetail, LegalMetadataPatch } from '@/shared/types/legal.type'
import { legalErrorMessage } from '../../legal.util'
import LegalMetadataFields from '../legal-metadata-fields'
import { metadataErrors, type LegalMetadataValues } from '../../legal-metadata'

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

/** Chỉ gửi trường đã đổi; ngày bị xóa gửi null */
function changes(before: LegalMetadataValues, after: LegalMetadataValues): Omit<LegalMetadataPatch, 'reason'> {
  const patch: Omit<LegalMetadataPatch, 'reason'> = {}
  for (const key of ['document_number', 'title', 'document_type'] as const)
    if (after[key].trim() !== before[key]) patch[key] = after[key].trim()
  if (after.issuer.trim() !== before.issuer) patch.issuer = after.issuer.trim() || null
  for (const key of ['issued_date', 'effective_from', 'effective_to'] as const)
    if (after[key] !== before[key]) patch[key] = after[key] || null
  if ([...after.tax_types].sort().join() !== [...before.tax_types].sort().join()) patch.tax_types = after.tax_types
  return patch
}

interface LegalEditDialogProps {
  doc: LegalDocumentDetail | null
  onClose: () => void
  onSaved: () => void
}

/** Sửa thông tin văn bản (PATCH, bắt buộc lý do). Văn bản đã công bố đổi ngay trong câu trả lời của trợ lý. */
const LegalEditDialog = ({ doc, onClose, onSaved }: LegalEditDialogProps) => {
  const [value, setValue] = useState<LegalMetadataValues | null>(null)
  const [reason, setReason] = useState('')
  const [submitted, setSubmitted] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setValue(doc ? fromDoc(doc) : null)
    setReason('')
    setSubmitted(false)
    setError(null)
  }, [doc])

  if (!doc || !value) return null
  const patch = changes(fromDoc(doc), value)
  const nothing = Object.keys(patch).length === 0

  const submit = async () => {
    setSubmitted(true)
    if (Object.keys(metadataErrors(value)).length || reason.trim().length < 5 || nothing) return
    setBusy(true)
    setError(null)
    try {
      await legalService.update(doc.document_id, { ...patch, reason: reason.trim() })
      onSaved()
    } catch (e) {
      setError(legalErrorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog
      open
      onClose={busy ? undefined : onClose}
      closeOnBackdrop={false}
      size='lg'
      icon='edit'
      title={`Sửa thông tin: ${doc.document_number}`}
      description={
        doc.active_version_id
          ? 'Văn bản đang được trợ lý dùng: thay đổi (nhất là ngày hiệu lực) có tác dụng ngay.'
          : 'Văn bản chưa công bố.'
      }
      footer={
        <>
          <Button onClick={onClose} disabled={busy}>
            Hủy
          </Button>
          <Button variant='primary' icon='save' loading={busy} disabled={nothing} onClick={() => void submit()}>
            Lưu thay đổi
          </Button>
        </>
      }
    >
      <div className='flex flex-col gap-4'>
        {error && <Alert tone='danger'>{error}</Alert>}
        <LegalMetadataFields idPrefix='legal-edit' value={value} onChange={setValue} showErrors={submitted} />
        <Field
          label='Lý do sửa'
          required
          htmlFor='legal-edit-reason'
          error={submitted && reason.trim().length < 5 ? 'Ghi lý do (ít nhất 5 ký tự)' : undefined}
        >
          <Textarea
            id='legal-edit-reason'
            rows={2}
            maxLength={500}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder='Vd. Sửa ngày hiệu lực theo bản gốc'
          />
        </Field>
      </div>
    </Dialog>
  )
}

export default LegalEditDialog
