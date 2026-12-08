import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router-dom'
import { reloadPage } from '@/shared/utils/chunk-error.util'
import RouteError from '.'

vi.mock('@/shared/utils/chunk-error.util', async (original) => ({
  ...(await original<typeof import('@/shared/utils/chunk-error.util')>()),
  reloadPage: vi.fn()
}))

// trang lỗi đặt ở route cha không đường dẫn, như router thật
const open = (fail: Error) => {
  const router = createMemoryRouter([
    { errorElement: <RouteError />, children: [{ path: '/', lazy: () => Promise.reject(fail) }] }
  ])
  render(<RouterProvider router={router} />)
}

afterEach(() => vi.restoreAllMocks())

it('trang tải lười lỗi: không khẳng định có bản mới (có thể chỉ là mạng chập chờn), bấm Tải lại trang', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  vi.spyOn(console, 'warn').mockImplementation(() => {})
  open(new TypeError('Failed to fetch dynamically imported module: http://localhost/assets/legal-abc.js'))
  expect(await screen.findByText('Chưa tải được trang')).toBeInTheDocument()
  expect(screen.getByText(/có thể ứng dụng vừa có bản mới hoặc mạng vừa bị gián đoạn/i)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Tải lại trang' }))
  expect(reloadPage).toHaveBeenCalled()
})

it('tải chunk lỗi khi máy đang mất mạng thì báo mất kết nối', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  vi.spyOn(console, 'warn').mockImplementation(() => {})
  vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false)
  open(new TypeError('Failed to fetch dynamically imported module: http://localhost/assets/legal-abc.js'))
  expect(await screen.findByText('Mất kết nối mạng')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Tải lại trang' })).toBeInTheDocument()
})

it('lỗi code thật thì hiện trang lỗi chung, không bảo có bản mới', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  vi.spyOn(console, 'warn').mockImplementation(() => {})
  open(new Error('Cannot read properties of undefined'))
  expect(await screen.findByText('Không mở được trang')).toBeInTheDocument()
  expect(screen.queryByText('Chưa tải được trang')).not.toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Về trang chủ' })).toBeInTheDocument()
})
