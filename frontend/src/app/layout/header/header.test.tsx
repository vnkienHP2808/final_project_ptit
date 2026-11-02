import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { ToastProvider } from '@/shared/design-system'
import Header from './index'

vi.mock('@/shared/hook/useAuthenHook', () => ({
  default: () => ({
    user: { userId: 1, username: 'ha', fullName: 'Trần Thu Hà', roles: ['ACCOUNTANT', 'HR_STAFF'] },
    logout: vi.fn(),
    clearSession: vi.fn()
  })
}))

afterEach(() => {
  delete document.documentElement.dataset.theme
  localStorage.clear()
})

it('account menu offers password change, a dark-mode switch and logout (Đợt 7 bật lại giao diện tối)', async () => {
  const { __resetThemeModeForTests } = await import('@/shared/hook/useThemeMode')
  __resetThemeModeForTests()
  render(
    <MemoryRouter initialEntries={['/products/3']}>
      <ToastProvider>
        <Header />
      </ToastProvider>
    </MemoryRouter>
  )
  expect(screen.getByText('Kế toán, Nhân sự')).toBeInTheDocument()
  expect(screen.getByText('Sản phẩm')).toHaveAttribute('aria-current', 'page')
  await userEvent.click(screen.getByRole('button', { name: 'Chuyển sang giao diện tối' }))
  expect(document.documentElement.dataset.theme).toBe('dark')
  await userEvent.click(screen.getByRole('button', { name: 'Chuyển sang giao diện sáng' }))
  expect(document.documentElement.dataset.theme).toBeUndefined()
  await userEvent.click(screen.getByRole('button', { name: 'Mở menu tài khoản' }))
  expect(screen.getByRole('menuitem', { name: 'Đổi mật khẩu' })).toBeInTheDocument()
  expect(screen.getByRole('menuitem', { name: 'Đăng xuất' })).toBeInTheDocument()
  await userEvent.click(screen.getByRole('menuitem', { name: 'Giao diện tối' }))
  expect(document.documentElement.dataset.theme).toBe('dark')
  await userEvent.click(screen.getByRole('button', { name: 'Mở menu tài khoản' }))
  await userEvent.click(screen.getByRole('menuitem', { name: 'Giao diện sáng' }))
  expect(document.documentElement.dataset.theme).toBeUndefined()
})
