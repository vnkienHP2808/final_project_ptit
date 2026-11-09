import { act, render, renderHook, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { ToastProvider, useToast, ConfirmProvider, useConfirm } from '@/shared/design-system'
import useNotificationHook from '@/shared/hook/useNotificationHook'

afterEach(() => vi.useRealTimers())

const ToastButton = ({ run }: { run: (t: ReturnType<typeof useToast>) => void }) => {
  const t = useToast()
  return <button onClick={() => run(t)}>go</button>
}

it('toast appears and auto-dismisses after 4s; errors stay 6s', () => {
  vi.useFakeTimers()
  render(
    <ToastProvider>
      <ToastButton
        run={(t) => {
          t.success('Đã lưu sản phẩm')
          t.danger('Không lưu được')
        }}
      />
    </ToastProvider>
  )
  act(() => screen.getByText('go').click())
  expect(screen.getByText('Đã lưu sản phẩm')).toBeInTheDocument()
  expect(screen.getByRole('alert')).toHaveTextContent('Không lưu được')
  act(() => {
    vi.advanceTimersByTime(4100)
  })
  expect(screen.queryByText('Đã lưu sản phẩm')).toBeNull()
  expect(screen.getByText('Không lưu được')).toBeInTheDocument()
  act(() => {
    vi.advanceTimersByTime(2000)
  })
  expect(screen.queryByText('Không lưu được')).toBeNull()
})

it('keeps at most 4 toasts, dropping the oldest', () => {
  render(
    <ToastProvider>
      <ToastButton run={(t) => ['1', '2', '3', '4', '5'].forEach((n) => t.info('Thông báo ' + n))} />
    </ToastProvider>
  )
  act(() => screen.getByText('go').click())
  expect(screen.queryByText('Thông báo 1')).toBeNull()
  expect(screen.getByText('Thông báo 5')).toBeInTheDocument()
  expect(document.querySelectorAll('.sb-toast')).toHaveLength(4)
})

it('toast close button removes it and useToast identity is stable', async () => {
  const wrapper = ({ children }: { children: ReactNode }) => <ToastProvider>{children}</ToastProvider>
  const { result, rerender } = renderHook(() => useToast(), { wrapper })
  const first = result.current
  rerender()
  expect(result.current).toBe(first)
  act(() => result.current.warning('Sắp hết hàng'))
  await userEvent.click(screen.getByRole('button', { name: 'Đóng' }))
  expect(screen.queryByText('Sắp hết hàng')).toBeNull()
})

it('useToast outside a provider throws a clear error', () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  expect(() => renderHook(() => useToast())).toThrow(/ToastProvider/)
})

it('confirm resolves true on confirm and false on Escape or cancel', async () => {
  const results: boolean[] = []
  const Btn = () => {
    const confirm = useConfirm()
    return (
      <button
        onClick={async () => results.push(await confirm({ title: 'Xóa sản phẩm', tone: 'danger', confirmText: 'Xóa' }))}
      >
        ask
      </button>
    )
  }
  render(
    <ConfirmProvider>
      <Btn />
    </ConfirmProvider>
  )
  await userEvent.click(screen.getByText('ask'))
  expect(screen.getByRole('button', { name: 'Xóa' })).toHaveClass('sb-btn--danger')
  await userEvent.click(screen.getByRole('button', { name: 'Xóa' }))
  await userEvent.click(screen.getByText('ask'))
  await userEvent.keyboard('{Escape}')
  await userEvent.click(screen.getByText('ask'))
  await userEvent.click(screen.getByRole('button', { name: 'Hủy' }))
  expect(results).toEqual([true, false, false])
  expect(screen.queryByRole('dialog')).toBeNull()
})

it('useNotificationHook keeps its API and shows design-system toasts', () => {
  const wrapper = ({ children }: { children: ReactNode }) => <ToastProvider>{children}</ToastProvider>
  const { result } = renderHook(() => useNotificationHook(), { wrapper })
  act(() => {
    result.current.showSuccess('Đã cập nhật')
    result.current.showError('Có lỗi xảy ra')
    result.current.showInfo('Đang đồng bộ')
  })
  expect(screen.getByText('Đã cập nhật').closest('.sb-toast')).not.toBeNull()
  expect(screen.getByRole('alert')).toHaveTextContent('Có lỗi xảy ra')
  expect(screen.getByText('Đang đồng bộ')).toBeInTheDocument()
})

it('confirm focuses Cancel for danger and the confirm button otherwise, so Enter answers the dialog', async () => {
  const results: boolean[] = []
  const Btn = ({ tone }: { tone: 'danger' | 'info' }) => {
    const confirm = useConfirm()
    return (
      <button onClick={async () => results.push(await confirm({ title: 'Chắc chưa', tone, confirmText: 'Đồng ý' }))}>
        ask-{tone}
      </button>
    )
  }
  render(
    <ConfirmProvider>
      <Btn tone='danger' />
      <Btn tone='info' />
    </ConfirmProvider>
  )
  await userEvent.click(screen.getByText('ask-danger'))
  await waitFor(() => expect(screen.getByRole('button', { name: 'Hủy' })).toHaveFocus())
  await userEvent.keyboard('{Enter}')
  await userEvent.click(screen.getByText('ask-info'))
  await waitFor(() => expect(screen.getByRole('button', { name: 'Đồng ý' })).toHaveFocus())
  await userEvent.keyboard('{Enter}')
  await waitFor(() => expect(results).toEqual([false, true]))
  expect(screen.queryByRole('dialog')).toBeNull()
})
