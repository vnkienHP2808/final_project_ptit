// Nhãn có dấu * bắt buộc (aria-hidden) nên tìm ô theo phần đầu của nhãn
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { ToastProvider } from '@/shared/design-system'
import ChangePasswordModal from './index'

const changePassword = vi.fn()
const clearSession = vi.fn()
const navigate = vi.fn()

vi.mock('@/shared/services/auth.service', () => ({ default: { changePassword: (v: unknown) => changePassword(v) } }))
vi.mock('@/shared/hook/useAuthenHook', () => ({ default: () => ({ clearSession }) }))
vi.mock('react-router-dom', async (orig) => ({
  ...(await orig<typeof import('react-router-dom')>()),
  useNavigate: () => navigate
}))

const renderModal = (onClose = vi.fn()) => {
  render(
    <MemoryRouter>
      <ToastProvider>
        <ChangePasswordModal open onClose={onClose} />
      </ToastProvider>
    </MemoryRouter>
  )
  return onClose
}

beforeEach(() => vi.clearAllMocks())

it('validates with the existing Vietnamese messages', async () => {
  renderModal()
  await userEvent.click(screen.getByRole('button', { name: 'Lưu' }))
  expect(await screen.findByText('Vui lòng nhập mật khẩu hiện tại')).toBeInTheDocument()
  expect(screen.getByText('Vui lòng nhập mật khẩu mới')).toBeInTheDocument()
  await userEvent.type(screen.getByLabelText(/^Mật khẩu mới/), '123')
  await userEvent.type(screen.getByLabelText(/^Nhập lại mật khẩu mới/), '999')
  await userEvent.click(screen.getByRole('button', { name: 'Lưu' }))
  expect(await screen.findByText('Mật khẩu mới tối thiểu 6 ký tự')).toBeInTheDocument()
  expect(screen.getByText('Mật khẩu nhập lại không khớp')).toBeInTheDocument()
  expect(changePassword).not.toHaveBeenCalled()
})

it('on success closes the form and requires logging in again', async () => {
  changePassword.mockResolvedValue({ data: { message: 'Đổi mật khẩu thành công' } })
  const onClose = renderModal()
  await userEvent.type(screen.getByLabelText(/^Mật khẩu hiện tại/), 'cu123456')
  await userEvent.type(screen.getByLabelText(/^Mật khẩu mới/), 'moi123456')
  await userEvent.type(screen.getByLabelText(/^Nhập lại mật khẩu mới/), 'moi123456')
  await userEvent.click(screen.getByRole('button', { name: 'Lưu' }))
  await waitFor(() => expect(onClose).toHaveBeenCalled())
  expect(changePassword).toHaveBeenCalledWith({
    oldPassword: 'cu123456',
    newPassword: 'moi123456',
    confirmPassword: 'moi123456'
  })
  // Hộp báo thành công không đóng được bằng Esc, chỉ có nút Đăng nhập lại
  await userEvent.keyboard('{Escape}')
  await userEvent.click(screen.getByRole('button', { name: 'Đăng nhập lại' }))
  expect(navigate).toHaveBeenCalledWith('/login', { replace: true })
  expect(clearSession).toHaveBeenCalled()
})

it('shows the API error and keeps the form open', async () => {
  changePassword.mockRejectedValue(new Error('Mật khẩu hiện tại không đúng'))
  const onClose = renderModal()
  await userEvent.type(screen.getByLabelText(/^Mật khẩu hiện tại/), 'sai')
  await userEvent.type(screen.getByLabelText(/^Mật khẩu mới/), 'moi123456')
  await userEvent.type(screen.getByLabelText(/^Nhập lại mật khẩu mới/), 'moi123456')
  await userEvent.click(screen.getByRole('button', { name: 'Lưu' }))
  expect(await screen.findByRole('alert')).toBeInTheDocument()
  expect(onClose).not.toHaveBeenCalled()
  expect(screen.getByRole('button', { name: 'Lưu' })).toBeEnabled()
})
