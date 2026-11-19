import { DescriptionList, Tag } from '@/shared/design-system'
import type { LegalDocumentDetail, LegalRelationView } from '@/shared/types/legal.type'
import { CHUNK_STATUS_LABELS, RELATION_LABELS } from '../../legal.constant'
import { documentTypeLabel, formatDay, taxTypeLabel } from '../../legal.util'
import { LegalStatusBadge } from '../legal-status-badge'

interface InfoTabProps {
  doc: LegalDocumentDetail
  onOpenDocument: (documentId: string) => void
}

const RelationRow = ({
  relation,
  direction,
  onOpen
}: {
  relation: LegalRelationView
  direction: 'outgoing' | 'incoming'
  onOpen: (id: string) => void
}) => (
  <li className='border-border-subtle flex flex-col gap-1 rounded-lg border px-3 py-2'>
    <div className='flex flex-wrap items-center gap-2 text-sm'>
      <span className='text-text-secondary'>{RELATION_LABELS[relation.relation_type][direction]}</span>
      <button
        type='button'
        className='text-text-link sb-num font-semibold hover:underline'
        onClick={() => onOpen(relation.document_id)}
      >
        {relation.document_number}
      </button>
      {relation.effective_from && (
        <span className='text-text-muted text-xs'>từ {formatDay(relation.effective_from)}</span>
      )}
    </div>
    <p className='text-text-secondary line-clamp-2 text-xs'>{relation.title}</p>
    {relation.affected_paths.length > 0 && (
      <p className='text-text-muted text-xs'>Phần bị ảnh hưởng: {relation.affected_paths.join('; ')}</p>
    )}
  </li>
)

/** Thông tin chung và quan hệ với văn bản khác (bấm số hiệu để mở văn bản kia) */
const InfoTab = ({ doc, onOpenDocument }: InfoTabProps) => {
  const counts = Object.entries(doc.chunk_counts).filter(([, n]) => n)
  const relations = [
    ...doc.relations.incoming.map((r) => ({ r, d: 'incoming' as const })),
    ...doc.relations.outgoing.map((r) => ({ r, d: 'outgoing' as const }))
  ]
  return (
    <div className='flex flex-col gap-5'>
      <DescriptionList
        items={[
          { label: 'Số hiệu', value: <span className='sb-num'>{doc.document_number}</span> },
          { label: 'Loại văn bản', value: documentTypeLabel(doc.document_type) },
          { label: 'Cơ quan ban hành', value: doc.issuer || '—' },
          { label: 'Ngày ban hành', value: formatDay(doc.issued_date) ?? '—' },
          { label: 'Hiệu lực từ', value: formatDay(doc.effective_from) ?? '—' },
          { label: 'Hết hiệu lực', value: formatDay(doc.effective_to) ?? 'Chưa xác định' },
          { label: 'Trạng thái', value: <LegalStatusBadge status={doc.effective_status} /> },
          {
            label: 'Loại thuế',
            value: doc.tax_types.length ? (
              <span className='flex flex-wrap gap-1'>
                {doc.tax_types.map((t) => (
                  <Tag key={t}>{taxTypeLabel(t)}</Tag>
                ))}
              </span>
            ) : (
              '—'
            )
          },
          {
            label: 'Số đoạn',
            value: counts.length
              ? counts
                  .map(
                    ([s, n]) =>
                      `${n?.toLocaleString('vi-VN')} ${CHUNK_STATUS_LABELS[s as keyof typeof CHUNK_STATUS_LABELS].toLowerCase()}`
                  )
                  .join(' · ')
              : '0'
          }
        ]}
      />
      {doc.error && <p className='text-status-danger-fg text-sm'>Lỗi khi nạp: {doc.error}</p>}
      <section aria-label='Quan hệ với văn bản khác' className='flex flex-col gap-2'>
        <h3 className='text-text-strong text-sm font-semibold'>Quan hệ với văn bản khác</h3>
        {relations.length ? (
          <ul className='flex flex-col gap-2'>
            {relations.map(({ r, d }) => (
              <RelationRow key={`${d}-${r.relation_id}`} relation={r} direction={d} onOpen={onOpenDocument} />
            ))}
          </ul>
        ) : (
          <p className='text-text-muted text-sm'>Chưa ghi nhận văn bản nào thay thế, sửa đổi hay bãi bỏ văn bản này.</p>
        )}
      </section>
    </div>
  )
}

export default InfoTab
