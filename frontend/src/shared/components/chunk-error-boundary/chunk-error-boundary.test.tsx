import { Component, type ReactNode } from 'react'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import ChunkErrorBoundary from '.'

const Broken = ({ error }: { error: Error }) => {
  throw error
}

// đứng thay trang lỗi của router: React 19 không ném lỗi render ra khỏi render() nên phải bắt bằng ranh giới ngoài
class Outer extends Component<{ children: ReactNode }, { message: string | null }> {
  state = { message: null as string | null }

  static getDerivedStateFromError(error: Error) {
    return { message: error.message }
  }

  render() {
    return this.state.message ? <p>Trang lỗi: {this.state.message}</p> : this.props.children
  }
}

afterEach(() => vi.restoreAllMocks())

it('hộp thoại tải lười lỗi thì hiện hộp báo thay vì kéo cả app, không khẳng định có bản mới; Đóng thì gọi onClose', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  const onClose = vi.fn()
  render(
    <ChunkErrorBoundary onClose={onClose}>
      <Broken error={new TypeError('Failed to fetch dynamically imported module: /assets/modal-x.js')} />
    </ChunkErrorBoundary>
  )
  expect(screen.getByText('Chưa mở được hộp thoại')).toBeInTheDocument()
  expect(screen.getByText(/có thể ứng dụng vừa có bản mới hoặc mạng vừa bị gián đoạn/i)).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Tải lại trang' })).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Đóng' }))
  expect(onClose).toHaveBeenCalled()
})

it('máy đang mất mạng thì báo mất kết nối', () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false)
  render(
    <ChunkErrorBoundary onClose={vi.fn()}>
      <Broken error={new TypeError('Failed to fetch dynamically imported module: /assets/modal-x.js')} />
    </ChunkErrorBoundary>
  )
  expect(screen.getByText('Mất kết nối mạng')).toBeInTheDocument()
})

it('lỗi khác ném tiếp cho trang lỗi của router', () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  render(
    <Outer>
      <ChunkErrorBoundary onClose={vi.fn()}>
        <Broken error={new Error('lỗi code')} />
      </ChunkErrorBoundary>
    </Outer>
  )
  expect(screen.getByText('Trang lỗi: lỗi code')).toBeInTheDocument()
  expect(screen.queryByText('Chưa mở được hộp thoại')).not.toBeInTheDocument()
})
