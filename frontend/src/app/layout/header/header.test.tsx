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

it('account menu offers password change and logout but no dark-mode switch while it is disabled', async () => {
  render(
    <MemoryRouter initialEntries={['/products/3']}>
      <ToastProvider>
        <Header />
      </ToastProvider>
    </MemoryRouter>
  )
  expect(screen.getByText('Kế toán, Nhân sự')).toBeInTheDocument()
  expect(screen.getByText('Sản phẩm')).toHaveAttribute('aria-current', 'page')
  await userEvent.click(screen.getByRole('button', { name: 'Mở menu tài khoản' }))
  expect(screen.getByRole('menuitem', { name: 'Đổi mật khẩu' })).toBeInTheDocument()
  expect(screen.getByRole('menuitem', { name: 'Đăng xuất' })).toBeInTheDocument()
  expect(screen.queryByRole('menuitem', { name: /Giao diện/ })).toBeNull()
})
