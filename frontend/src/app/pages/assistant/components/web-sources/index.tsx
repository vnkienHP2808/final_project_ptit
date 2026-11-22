import { Icon } from '@/shared/design-system'
import type { WebSource } from '@/shared/types/ai.type'

interface WebSourcesProps {
  sources?: WebSource[]
}

/**
 * Nguồn web tham khảo (spec 2026-11-20-web-search §4.6): trang trợ lý tìm thấy trên các tên miền được phép khi kho
 * thiếu văn bản. Chưa đối chiếu nên tách khỏi căn cứ; không hiện trích đoạn web.
 */
const WebSources = ({ sources = [] }: WebSourcesProps) => {
  if (!sources.length) return null
  return (
    <section className='border-border-subtle mt-1 rounded-lg border px-3 py-2' aria-label='Nguồn web tham khảo'>
      <div className='text-text-secondary mb-1 flex items-center gap-1.5 text-xs font-semibold'>
        <Icon name='global' size={12} />
        Nguồn web tham khảo (chưa đối chiếu)
      </div>
      <ul className='flex flex-col gap-1.5'>
        {sources.map((s) => {
          const missing = s.documents.filter((d) => d.in_corpus === false)
          return (
            <li key={s.label} className='min-w-0 text-xs'>
              <a
                href={s.url}
                target='_blank'
                rel='noopener noreferrer'
                className='text-text-link inline-flex max-w-full items-center gap-1 font-medium hover:underline'
                title={s.url}
              >
                <span className='truncate'>{s.title || s.url}</span>
                <Icon name='link' size={11} />
              </a>
              <div className='text-text-secondary flex flex-wrap items-center gap-x-2 gap-y-0.5'>
                <span>{s.domain}</span>
                {s.kind === 'secondary' && <span className='italic'>trang tổng hợp</span>}
                {missing.map((d) => (
                  <span key={d.number} className='text-text-strong'>
                    {d.number}: Chưa có trong kho
                  </span>
                ))}
              </div>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

export default WebSources
