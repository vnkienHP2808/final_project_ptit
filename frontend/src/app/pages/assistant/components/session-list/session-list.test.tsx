import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import SessionList from './index'

const sessions = [
  {
    id: 'vat',
    title: '**Thuế GTGT**',
    status: 'active',
    updated_at: '2026-11-21T08:00:00Z',
    last_message_excerpt: 'Đối chiếu sản phẩm'
  },
  {
    id: 'invoice',
    title: 'Hóa đơn trả hàng',
    status: 'active',
    updated_at: '2026-11-20T08:00:00Z',
    last_message_excerpt: 'Hóa đơn điều chỉnh'
  }
]

it('searches Vietnamese titles and excerpts without accents, then restores the list when cleared', async () => {
  const select = vi.fn()
  render(
    <SessionList
      sessions={sessions}
      activeId='vat'
      hasMore={false}
      loading={false}
      error={null}
      onSelect={select}
      onClose={vi.fn()}
      onLoadMore={vi.fn()}
      onRetry={vi.fn()}
    />
  )
  const search = screen.getByRole('searchbox', { name: 'Tìm trong lịch sử' })
  await userEvent.type(search, 'doi chieu')
  expect(screen.getByText('Thuế GTGT')).toBeInTheDocument()
  expect(screen.queryByText('Hóa đơn trả hàng')).toBeNull()
  await userEvent.clear(search)
  await userEvent.type(search, 'hoa don')
  await userEvent.click(screen.getByText('Hóa đơn trả hàng'))
  expect(select).toHaveBeenCalledWith('invoice')
  await userEvent.clear(search)
  expect(screen.getByText('Thuế GTGT')).toBeInTheDocument()
  expect(screen.getByText('Hóa đơn trả hàng')).toBeInTheDocument()
})

it('keeps pagination available for a search with no match, and offers retry after an API error', async () => {
  const more = vi.fn()
  const retry = vi.fn()
  const props = {
    sessions,
    activeId: null,
    hasMore: true,
    loading: false,
    error: null,
    onSelect: vi.fn(),
    onClose: vi.fn(),
    onLoadMore: more,
    onRetry: retry
  }
  const view = render(<SessionList {...props} />)
  await userEvent.type(screen.getByRole('searchbox', { name: 'Tìm trong lịch sử' }), 'không khớp')
  expect(screen.getByText(/Không có cuộc trò chuyện khớp/)).toBeInTheDocument()
  expect(screen.getByText(/2 cuộc trò chuyện đã tải/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Tải thêm' }))
  expect(more).toHaveBeenCalledOnce()
  view.rerender(<SessionList {...props} error='Không tải được lịch sử' />)
  await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
  expect(retry).toHaveBeenCalledOnce()
})
