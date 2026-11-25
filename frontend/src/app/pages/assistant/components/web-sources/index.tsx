import { Button, Icon } from '@/shared/design-system'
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

interface WebSearchButtonProps {
  pending: boolean
  onSearch: () => void
}

/**
 * "Tìm thêm trên web" dưới câu trả lời có phần "Nguồn trong kho chưa có": người dùng quyết định tìm, hệ thống chỉ tìm
 * trên các trang được phép; kết quả là nguồn tham khảo chưa đối chiếu, không thay căn cứ trong kho.
 */
const WebSearchButton = ({ pending, onSearch }: WebSearchButtonProps) => (
  <div className='mt-1 flex flex-wrap items-center gap-2'>
    <Button size='sm' variant='secondary' icon='global' loading={pending} disabled={pending} onClick={onSearch}>
      {pending ? 'Đang tìm trên các trang được phép…' : 'Tìm thêm trên web'}
    </Button>
    <span className='text-text-secondary text-xs'>Cho phần kho chưa có; kết quả chỉ để tham khảo.</span>
  </div>
)

export { WebSearchButton }
export default WebSources
