import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import HeroPage from './index'

const auth = vi.hoisted(() => ({ isLogin: false }))
vi.mock('@/shared/hook/useAuthenHook', () => ({ default: () => auth }))

it('introduces the app publicly and sends visitors to the existing login flow', () => {
  auth.isLogin = false
  render(
    <MemoryRouter>
      <HeroPage />
    </MemoryRouter>
  )
  expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Quản lý rõ ràng.')
  for (const link of screen.getAllByRole('link', { name: 'Đăng nhập và bắt đầu' }))
    expect(link).toHaveAttribute('href', '/login')
  expect(screen.getByRole('link', { name: 'Xem cách hoạt động' })).toHaveAttribute('href', '#tinh-nang')
  expect(screen.getByText('Không gian làm việc · Dữ liệu minh họa')).toBeInTheDocument()
})

it('sends signed-in users back to the dashboard and restores the document title when leaving', () => {
  auth.isLogin = true
  const title = document.title
  const view = render(
    <MemoryRouter>
      <HeroPage />
    </MemoryRouter>
  )
  for (const link of screen.getAllByRole('link', { name: 'Mở không gian làm việc' }))
    expect(link).toHaveAttribute('href', '/')
  view.unmount()
  expect(document.title).toBe(title)
})
