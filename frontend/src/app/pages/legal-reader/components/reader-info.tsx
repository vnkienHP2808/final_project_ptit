import { Link } from 'react-router-dom'
import { Button, DescriptionList, Tag } from '@/shared/design-system'
import type { LegalReading } from '@/shared/types/legal.type'
import { LegalStatusBadge, LegalVersionBadge } from '@/app/pages/legal/components/legal-status-badge'
import { RELATION_LABELS } from '@/app/pages/legal/legal.constant'
import { documentTypeLabel, formatDay, taxTypeLabel } from '@/app/pages/legal/legal.util'

interface ReaderInfoProps {
  data: LegalReading
  downloading: boolean
  onDownload: () => void
  onAsk: (() => void) | null
  onManage: () => void
}

const Heading = ({ children }: { children: string }) => (
  <h3 className='text-text-muted mt-5 mb-2 text-xs font-semibold tracking-wide uppercase'>{children}</h3>
)

/** Cột thông tin bên phải: mốc thời gian, hiệu lực, sửa đổi/thay thế theo quan hệ trong kho, phiên bản, file gốc */
const ReaderInfo = ({ data, downloading, onDownload, onAsk, onManage }: ReaderInfoProps) => {
  const doc = data.document
  const incoming = data.relations.incoming
  const changes = incoming.filter((r) => r.relation_type === 'amends')
  const ended = incoming.filter((r) => r.relation_type !== 'amends')
  const at = data.version.published_at

  return (
    <div className='bg-surface-card border-border-subtle rounded-lg border p-4'>
      <div className='text-text-muted text-xs'>{documentTypeLabel(doc.document_type)}</div>
      <div className='text-text-strong mt-1 text-lg font-semibold'>{doc.document_number}</div>
      <p className='text-text-body mt-1 text-sm leading-snug'>{doc.title}</p>
      {doc.tax_types.length > 0 && (
        <div className='mt-2 flex flex-wrap gap-1'>
          {doc.tax_types.map((t) => (
            <Tag key={t}>{taxTypeLabel(t)}</Tag>
          ))}
        </div>
      )}

      <Heading>Mốc thời gian</Heading>
      <DescriptionList
        items={[
          { label: 'Ngày ban hành', value: formatDay(doc.issued_date) },
          { label: 'Hiệu lực từ', value: formatDay(doc.effective_from) },
          ...(doc.effective_to ? [{ label: 'Hết hiệu lực', value: formatDay(doc.effective_to) }] : [])
        ]}
      />

      <Heading>Tình trạng</Heading>
      <DescriptionList
        items={[
          { label: 'Hiệu lực', value: <LegalStatusBadge status={doc.effective_status} /> },
          { label: 'Trợ lý', value: doc.status === 'withdrawn' ? 'Ngừng dùng' : 'Đang dùng' },
          ...(at ? [{ label: 'Cập nhật kho', value: formatDay(at) }] : []),
          {
            label: 'Sửa đổi',
            value: changes.length ? (
              <span className='flex flex-col gap-0.5'>
                {changes.map((r) => (
                  <Link key={r.relation_id} className='text-text-link' to={`/legal/read/${r.document_id}`}>
                    {r.document_number}
                  </Link>
                ))}
              </span>
            ) : (
              // Kho chỉ biết văn bản đã nạp vào kho
              'Chưa có văn bản sửa đổi trong kho'
            )
          },
          ...ended.map((r) => ({
            label: RELATION_LABELS[r.relation_type].incoming,
            value: (
              <Link className='text-text-link' to={`/legal/read/${r.document_id}`}>
                {r.document_number}
                {r.effective_from ? ` (từ ${formatDay(r.effective_from)})` : ''}
              </Link>
            )
          }))
        ]}
      />

      <Heading>Phiên bản</Heading>
      <div className='flex flex-wrap items-center gap-2 text-sm'>
        <span className='text-text-body'>Bản {data.version.version_no}</span>
        {data.version.is_active ? (
          <Tag tone='success'>Đang dùng</Tag>
        ) : (
          <LegalVersionBadge status={data.version.review_status} />
        )}
      </div>

      <div className='mt-5 flex flex-col gap-2'>
        <Button icon='download' variant='secondary' block loading={downloading} onClick={onDownload}>
          Tải văn bản gốc{data.version.file_ext ? ` (.${data.version.file_ext})` : ''}
        </Button>
        <Button icon='setting' variant='ghost' block onClick={onManage}>
          Mở trong trang quản lý
        </Button>
      </div>

      {onAsk && (
        <button
          type='button'
          onClick={onAsk}
          className='border-border-default hover:bg-surface-hover mt-5 w-full rounded-lg border p-3 text-left'
        >
          <span className='text-text-strong block text-sm font-semibold'>Hỏi Trợ lý về văn bản này</span>
          <span className='text-text-muted text-xs'>Tóm tắt, giải thích hoặc hỏi áp dụng vào doanh nghiệp</span>
        </button>
      )}
    </div>
  )
}

export default ReaderInfo
