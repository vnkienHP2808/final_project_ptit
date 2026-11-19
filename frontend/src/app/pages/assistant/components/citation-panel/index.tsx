import { Link } from 'react-router-dom'
import { Badge, Icon, SidePanel } from '@/shared/design-system'
import type { CitationGroup } from '../../assistant.type'

interface CitationPanelProps {
  source: CitationGroup | null
  onClose: () => void
}

/** Nguồn trích dẫn mở từ [C1] hoặc từ danh sách căn cứ: số hiệu văn bản, điều khoản và nguyên văn đoạn trích */
const CitationPanel = ({ source, onClose }: CitationPanelProps) => {
  if (!source) return null
  return (
    <SidePanel
      overlay
      eyebrow={`Nguồn trích dẫn ${source.label}`}
      title={source.documentNumber ?? 'Văn bản chưa rõ số hiệu'}
      onClose={onClose}
    >
      <div className='flex flex-col gap-[18px]'>
        {source.structurePath && (
          <div className='flex flex-wrap gap-2'>
            <Badge tone='neutral' dot={false}>
              {source.structurePath}
            </Badge>
          </div>
        )}
        <div>
          <div className='text-text-muted mb-2' style={{ font: 'var(--type-label)' }}>
            Đoạn được trích dẫn
          </div>
          <div className='flex flex-col gap-2'>
            {source.quotes.map((q, i) => (
              <blockquote key={i} className='sb-source__quote'>
                {q}
              </blockquote>
            ))}
          </div>
        </div>
        <p className='text-text-muted text-xs leading-relaxed'>
          Trích từ kho văn bản pháp luật của trợ lý. Đối chiếu với văn bản gốc trước khi áp dụng.
        </p>
        {source.documentNumber && (
          <Link
            to={`/legal/read?${new URLSearchParams({
              number: source.documentNumber,
              ...(source.chunkId ? { chunk: source.chunkId } : {})
            })}`}
            className='text-text-link inline-flex items-center gap-1.5 text-sm font-medium hover:underline'
          >
            <Icon name='book' size={14} />
            Mở trong Kho luật
          </Link>
        )}
      </div>
    </SidePanel>
  )
}

export default CitationPanel
