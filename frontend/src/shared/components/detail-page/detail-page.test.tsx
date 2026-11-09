import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import DetailPage from '.'

const renderPage = (props: Partial<Parameters<typeof DetailPage>[0]>) =>
  render(
    <MemoryRouter initialEntries={['/products/9']}>
      <Routes>
        <Route path='/products' element={<p>Danh sách</p>} />
        <Route
          path='/products/:id'
          element={
            <DetailPage
              status='ready'
              title='Nước suối'
              backTo='/products'
              backLabel='Về danh sách sản phẩm'
              aside={<p>Cột phải</p>}
              {...props}
            >
              <p>Nội dung chính</p>
            </DetailPage>
          }
        />
      </Routes>
    </MemoryRouter>
  )

it('renders the header, actions, tabs, main content and the right column', async () => {
  const change = vi.fn()
  renderPage({
    actions: <button>Sửa</button>,
    tabs: [
      { value: 'info', label: 'Thông tin' },
      { value: 'variants', label: 'Biến thể', count: 2 }
    ],
    tab: 'info',
    onTabChange: change
  })
  expect(screen.getByRole('heading', { name: 'Nước suối' })).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Sửa' })).toBeInTheDocument()
  expect(screen.getByText('Nội dung chính')).toBeInTheDocument()
  expect(screen.getByText('Cột phải')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('tab', { name: /Biến thể/ }))
  expect(change).toHaveBeenCalledWith('variants')
})

it('shows not found with a way back to the list', async () => {
  renderPage({ status: 'not-found', notFoundTitle: 'Không tìm thấy sản phẩm' })
  expect(screen.getByText('Không tìm thấy sản phẩm')).toBeInTheDocument()
  expect(screen.queryByText('Nội dung chính')).toBeNull()
  await userEvent.click(screen.getByRole('button', { name: 'Về danh sách sản phẩm' }))
  expect(screen.getByText('Danh sách')).toBeInTheDocument()
})

it('shows the load error with retry, and a loading state', async () => {
  const retry = vi.fn()
  const { unmount } = renderPage({ status: 'error', errorMessage: 'Mất kết nối máy chủ', onRetry: retry })
  expect(screen.getByText('Mất kết nối máy chủ')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
  expect(retry).toHaveBeenCalled()
  unmount()
  renderPage({ status: 'loading' })
  expect(screen.getByRole('status')).toBeInTheDocument()
  expect(screen.queryByText('Nội dung chính')).toBeNull()
})
