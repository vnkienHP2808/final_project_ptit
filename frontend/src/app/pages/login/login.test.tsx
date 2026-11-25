import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { ToastProvider } from '@/shared/design-system'
import LoginPage from './index'

const login = vi.fn()
const navigate = vi.fn()
let isLogin = false

vi.mock('@/shared/hook/useAuthenHook', () => ({ default: () => ({ login, isLogin }) }))
vi.mock('react-router-dom', async (orig) => ({
  ...(await orig<typeof import('react-router-dom')>()),
  useNavigate: () => navigate
}))

const renderPage = (entry: string | { pathname: string; state?: unknown } = '/login') =>
  render(
    <MemoryRouter initialEntries={[entry]}>
      <ToastProvider>
        <LoginPage />
      </ToastProvider>
    </MemoryRouter>
  )

const fill = async (username: string, password: string) => {
  if (username) await userEvent.type(screen.getByLabelText(/^Tên đăng nhập/), username)
  if (password) await userEvent.type(screen.getByLabelText(/^Mật khẩu/), password)
}

beforeEach(() => {
  vi.clearAllMocks()
  isLogin = false
})

it('shows the existing validation messages when fields are empty', async () => {
  renderPage()
  await userEvent.click(screen.getByRole('button', { name: 'Đăng nhập' }))
  expect(await screen.findByText('Vui lòng nhập tên đăng nhập')).toBeInTheDocument()
  expect(screen.getByText('Vui lòng nhập mật khẩu')).toBeInTheDocument()
  expect(login).not.toHaveBeenCalled()
})

it('logs in once even when the button is clicked again while waiting', async () => {
  let finish!: () => void
  login.mockReturnValue(new Promise<void>((r) => (finish = r)))
  renderPage({ pathname: '/login', state: { from: { pathname: '/products' } } })
  await fill('ketoan.ha', 'matkhau1')
  const button = screen.getByRole('button', { name: /Đăng nhập/ })
  await userEvent.click(button)
  expect(button).toBeDisabled()
  expect(button).toHaveAttribute('aria-busy', 'true')
  await userEvent.click(button)
  expect(login).toHaveBeenCalledTimes(1)
  expect(login).toHaveBeenCalledWith({ username: 'ketoan.ha', password: 'matkhau1' })
  finish()
  await waitFor(() => expect(navigate).toHaveBeenCalledWith('/products', { replace: true }))
  expect(await screen.findByText('Đăng nhập thành công')).toBeInTheDocument()
})

it('goes home after login when there is no previous page', async () => {
  login.mockResolvedValue(undefined)
  renderPage()
  await fill('admin', '123456')
  await userEvent.click(screen.getByRole('button', { name: 'Đăng nhập' }))
  await waitFor(() => expect(navigate).toHaveBeenCalledWith('/', { replace: true }))
})

it('shows the error and lets the user try again when login fails', async () => {
  login.mockRejectedValue(new Error('network'))
  renderPage()
  await fill('admin', 'sai')
  await userEvent.click(screen.getByRole('button', { name: 'Đăng nhập' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Có lỗi xảy ra. Vui lòng thử lại.')
  expect(screen.getByRole('button', { name: 'Đăng nhập' })).toBeEnabled()
  expect(navigate).not.toHaveBeenCalled()
})

it('tells the user once that the session expired', async () => {
  renderPage('/login?expired=1')
  expect(await screen.findByText('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.')).toBeInTheDocument()
  expect(navigate).toHaveBeenCalledWith('/login', { replace: true })
})

it('shows the brand and the page background', () => {
  renderPage()
  expect(screen.getByAltText('SmallBiz Manager')).toBeInTheDocument()
  expect(screen.getByText('Hệ thống hỗ trợ quản lý doanh nghiệp')).toBeInTheDocument()
})
