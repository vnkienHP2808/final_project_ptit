import { Link } from 'react-router-dom'
import { SidePanel } from '@/shared/design-system'
import type { LegalReading, LegalRelationView } from '@/shared/types/legal.type'
import { RELATION_LABELS } from '@/app/pages/legal/legal.constant'
import { formatDay } from '@/app/pages/legal/legal.util'

interface TocDrawerProps {
  data: LegalReading
  onClose: () => void
  onArticle: (path: string) => void
  onAppendix: (chunkId: string) => void
}

/** Mục lục: Chương/Mục/Điều theo thứ tự, rồi phụ lục và biểu mẫu */
const TocDrawer = ({ data, onClose, onArticle, onAppendix }: TocDrawerProps) => (
  <SidePanel overlay title='Mục lục' eyebrow={data.document.document_number} onClose={onClose} width={380}>
    <nav aria-label='Mục lục' className='flex flex-col text-sm'>
      {data.blocks.map((b, i) => {
        if (b.kind === 'chapter')
          return (
            <div key={i} className='text-text-strong mt-3 mb-1 font-semibold first:mt-0'>
              {b.label}
              {b.title ? `. ${b.title}` : ''}
            </div>
          )
        if (b.kind === 'section')
          return (
            <div key={i} className='text-text-secondary mt-2 mb-1 pl-2 font-medium'>
              {b.label}
              {b.title ? `. ${b.title}` : ''}
            </div>
          )
        if (b.kind !== 'article' || !b.path) return null
        const heading = (b.content ?? '').split('\n')[0]
        return (
          <button
            key={b.chunk_id ?? i}
            type='button'
            className='text-text-body hover:bg-surface-hover rounded px-2 py-1 text-left'
            onClick={() => {
              onArticle(b.path as string)
              onClose()
            }}
          >
            {heading || b.path}
          </button>
        )
      })}
      {!data.blocks.some((b) => b.kind === 'article') && (
        <p className='text-text-muted'>Văn bản này không chia Điều; đọc liền một mạch.</p>
      )}
      {data.appendices.length > 0 && (
        <>
          <div className='text-text-strong mt-4 mb-1 font-semibold'>Phụ lục, biểu mẫu</div>
          {data.appendices.map((a) => (
            <button
              key={a.chunk_id}
              type='button'
              className='text-text-body hover:bg-surface-hover rounded px-2 py-1 text-left'
              onClick={() => {
                onAppendix(a.chunk_id)
                onClose()
              }}
            >
              {a.label}
              {a.title ? ` · ${a.title}` : ''}
            </button>
          ))}
        </>
      )}
    </nav>
  </SidePanel>
)

const RelationList = ({ items, label }: { items: LegalRelationView[]; label: (r: LegalRelationView) => string }) => (
  <ul className='flex flex-col gap-2'>
    {items.map((r) => (
      <li key={r.relation_id} className='border-border-subtle rounded-md border p-2 text-sm'>
        <div className='text-text-muted text-xs'>{label(r)}</div>
        <Link className='text-text-link font-medium' to={`/legal/read/${r.document_id}`}>
          {r.document_number}
        </Link>
        {r.affected_paths.length > 0 && (
          <div className='text-text-secondary text-xs'>Áp dụng cho: {r.affected_paths.join(', ')}</div>
        )}
        {r.effective_from && <div className='text-text-secondary text-xs'>Từ {formatDay(r.effective_from)}</div>}
      </li>
    ))}
  </ul>
)

/** Quan hệ với văn bản khác trong kho, nhìn từ văn bản đang đọc */
const RelationsDrawer = ({ data, onClose }: { data: LegalReading; onClose: () => void }) => {
  const { outgoing, incoming } = data.relations
  return (
    <SidePanel overlay title='Văn bản liên quan' eyebrow={data.document.document_number} onClose={onClose} width={380}>
      {outgoing.length + incoming.length === 0 ? (
        <p className='text-text-muted text-sm'>Kho chưa ghi quan hệ nào của văn bản này với văn bản khác.</p>
      ) : (
        <div className='flex flex-col gap-4'>
          {incoming.length > 0 && (
            <section>
              <h3 className='text-text-strong mb-2 text-sm font-semibold'>Văn bản tác động tới văn bản này</h3>
              <RelationList items={incoming} label={(r) => RELATION_LABELS[r.relation_type].incoming} />
            </section>
          )}
          {outgoing.length > 0 && (
            <section>
              <h3 className='text-text-strong mb-2 text-sm font-semibold'>Văn bản này tác động tới</h3>
              <RelationList items={outgoing} label={(r) => RELATION_LABELS[r.relation_type].outgoing} />
            </section>
          )}
        </div>
      )}
    </SidePanel>
  )
}

export { RelationsDrawer, TocDrawer }
