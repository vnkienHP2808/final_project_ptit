import { Button, DateText, Tag } from '@/shared/design-system'
import type { LegalDocumentDetail, LegalVersionView } from '@/shared/types/legal.type'
import { LegalVersionBadge } from '../legal-status-badge'

interface VersionsTabProps {
  doc: LegalDocumentDetail
  canWrite: boolean
  onReview: (versionId: string) => void
  onRestore: (version: LegalVersionView) => void
}

const reportText = (v: LegalVersionView) => {
  const r = v.ingest_report
  const parts = [
    r.articles ? `${r.articles} Điều` : null,
    r.clauses ? `${r.clauses} Khoản` : null,
    r.appendices ? `${r.appendices} phụ lục` : null,
    r.forms ? `${r.forms} biểu mẫu` : null
  ].filter(Boolean)
  return parts.join(' · ')
}

/** Lịch sử phiên bản, mới nhất trên cùng; người duyệt duyệt bản nháp hoặc khôi phục bản cũ đã công bố */
const VersionsTab = ({ doc, canWrite, onReview, onRestore }: VersionsTabProps) => {
  const versions = [...doc.versions].sort((a, b) => b.version_no - a.version_no)
  return (
    <ol className='flex flex-col gap-2'>
      {versions.map((v) => {
        const current = v.version_id === doc.active_version_id
        const restorable = canWrite && !current && v.review_status === 'published' && doc.status !== 'withdrawn'
        return (
          <li
            key={v.version_id}
            className={`flex items-start gap-3 rounded-lg border px-3 py-2.5 ${current ? 'border-border-focus' : 'border-border-subtle'}`}
          >
            <div className='min-w-0 flex-1'>
              <div className='flex flex-wrap items-center gap-2'>
                <span className='text-text-strong text-sm font-semibold'>Phiên bản {v.version_no}</span>
                <LegalVersionBadge status={v.review_status} />
                {current && <Tag tone='success'>Đang dùng</Tag>}
              </div>
              <p className='text-text-muted mt-0.5 text-xs'>
                Tải lên <DateText value={v.created_at} mode='datetime' />
                {v.uploaded_by ? ` bởi tài khoản #${v.uploaded_by}` : ''}
                {v.published_at && (
                  <>
                    {' · '}công bố <DateText value={v.published_at} mode='datetime' />
                  </>
                )}
              </p>
              {reportText(v) && <p className='text-text-secondary mt-0.5 text-xs'>{reportText(v)}</p>}
            </div>
            {canWrite && v.review_status === 'in_review' && (
              <Button size='sm' variant='primary' icon='safety-certificate' onClick={() => onReview(v.version_id)}>
                Duyệt
              </Button>
            )}
            {restorable && (
              <Button size='sm' icon='rollback' onClick={() => onRestore(v)}>
                Khôi phục
              </Button>
            )}
          </li>
        )
      })}
    </ol>
  )
}

export default VersionsTab
