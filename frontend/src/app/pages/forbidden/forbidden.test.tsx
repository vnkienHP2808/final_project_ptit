import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import ForbiddenPage from './index'

const renderAt403 = () =>
  render(
    <MemoryRouter initialEntries={['/403']}>
      <Routes>
        <Route path='/' element={<div>Trang chủ giả</div>} />
        <Route path='/403' element={<ForbiddenPage />} />
      </Routes>
    </MemoryRouter>
  )

it('hiện trạng thái không có quyền kèm mã 403 và câu cũ', () => {
  renderAt403()
  expect(screen.getByRole('heading', { name: 'Không có quyền truy cập' })).toBeInTheDocument()
  expect(
    screen.getByText('Bạn không có quyền xem trang này. Liên hệ quản trị viên nếu cho rằng đây là nhầm lẫn')
  ).toBeInTheDocument()
  expect(screen.getByText('403')).toBeInTheDocument()
})

it('nút Về trang chủ đưa về /', async () => {
  renderAt403()
  await userEvent.click(screen.getByRole('button', { name: 'Về trang chủ' }))
  expect(screen.getByText('Trang chủ giả')).toBeInTheDocument()
})
