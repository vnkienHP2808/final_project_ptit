import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { vi } from 'vitest'
import type { WebSource } from '@/shared/types/ai.type'
import WebSources, { WebSearchButton } from '.'

const SOURCES: WebSource[] = [
  {
    label: 'W1',
    title: 'Thông tư 20/2026/TT-BTC',
    url: 'https://vbpl.vn/a',
    domain: 'vbpl.vn',
    kind: 'official',
    documents: [
      { number: '20/2026/TT-BTC', in_corpus: false },
      { number: '80/2021/TT-BTC', in_corpus: true },
      { number: '1/2026/NĐ-CP', in_corpus: null }
    ]
  },
  {
    label: 'W2',
    title: 'Bài tổng hợp',
    url: 'https://thuvienphapluat.vn/b',
    domain: 'thuvienphapluat.vn',
    kind: 'secondary',
    documents: []
  }
]

it('lists the web sources apart, as links that open safely, with no snippet (spec 2026-11-20-web-search)', () => {
  render(<WebSources sources={SOURCES} />)
  expect(screen.getByText('Nguồn web tham khảo (chưa đối chiếu)')).toBeInTheDocument()
  const link = screen.getByRole('link', { name: /Thông tư 20\/2026\/TT-BTC/ })
  expect(link).toHaveAttribute('href', 'https://vbpl.vn/a')
  expect(link).toHaveAttribute('target', '_blank')
  expect(link).toHaveAttribute('rel', 'noopener noreferrer')
  expect(screen.getByText('vbpl.vn')).toBeInTheDocument()
  expect(screen.getAllByText('trang tổng hợp')).toHaveLength(1)
  // Only a number the corpus is known to lack is marked; an unknown lookup says nothing
  expect(screen.getByText('20/2026/TT-BTC: Chưa có trong kho')).toBeInTheDocument()
  expect(screen.queryByText(/80\/2021\/TT-BTC/)).toBeNull()
  expect(screen.queryByText(/1\/2026\/NĐ-CP/)).toBeNull()
})

it('renders nothing without web sources', () => {
  const { container } = render(<WebSources sources={[]} />)
  expect(container).toBeEmptyDOMElement()
})

it('the web search button asks only when clicked and waits while searching', async () => {
  const onSearch = vi.fn()
  const { rerender } = render(<WebSearchButton pending={false} onSearch={onSearch} />)
  expect(onSearch).not.toHaveBeenCalled()
  await userEvent.click(screen.getByRole('button', { name: /Tìm thêm trên web/ }))
  expect(onSearch).toHaveBeenCalledTimes(1)
  rerender(<WebSearchButton pending onSearch={onSearch} />)
  expect(screen.getByRole('button', { name: /Đang tìm trên các trang được phép/ })).toBeDisabled()
})
