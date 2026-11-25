import { act, render, screen } from '@testing-library/react'
import { LoadingProvider } from '@/shared/context/LoadingContext'
import useLoadingHook from '@/shared/hook/useLoadingHook'
import GlobalLoading from '.'

let api: ReturnType<typeof useLoadingHook> | null = null
const Grab = () => {
  api = useLoadingHook()
  return null
}

it('shows a design-system spinner overlay only while loading (Đợt 7: thay Spin của Ant Design)', () => {
  render(
    <LoadingProvider>
      <Grab />
      <GlobalLoading />
    </LoadingProvider>
  )
  expect(screen.queryByRole('status')).toBeNull()

  act(() => api?.start())
  const spinner = screen.getByRole('status', { name: 'Đang xử lý' })
  expect(spinner).toHaveClass('sb-spinner')
  // Lớp phủ dùng token nền phủ và nằm dưới toast để thông báo lỗi vẫn đọc được
  const overlay = spinner.parentElement
  expect(overlay?.className).toMatch(/bg-\[var\(--surface-overlay\)\]/)
  expect(overlay?.className).toMatch(/z-\[calc\(var\(--z-toast\)-1\)\]/)
  expect(document.querySelector('.ant-spin')).toBeNull()

  act(() => api?.finish())
  expect(screen.queryByRole('status')).toBeNull()
})
