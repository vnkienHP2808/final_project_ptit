import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import NotFoundPage from './index'

const renderAtUnknown = () =>
  render(
    <MemoryRouter initialEntries={['/khong-ton-tai']}>
      <Routes>
        <Route path='/' element={<div>Trang chủ giả</div>} />
        <Route path='*' element={<NotFoundPage />} />
      </Routes>
    </MemoryRouter>
  )

it('hiện trạng thái không tìm thấy trang kèm mã 404 và câu cũ', () => {
  renderAtUnknown()
  expect(screen.getByRole('heading', { name: 'Không tìm thấy trang' })).toBeInTheDocument()
  expect(screen.getByText('Trang bạn tìm không tồn tại hoặc đã bị di chuyển.')).toBeInTheDocument()
  expect(screen.getByText('404')).toBeInTheDocument()
})

it('nút Về trang chủ đưa về /', async () => {
  renderAtUnknown()
  await userEvent.click(screen.getByRole('button', { name: 'Về trang chủ' }))
  expect(screen.getByText('Trang chủ giả')).toBeInTheDocument()
})
