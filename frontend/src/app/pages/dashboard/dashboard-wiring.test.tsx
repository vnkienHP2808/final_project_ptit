// Test nối dây giữa trang và hook useDashboard: mock hook để kiểm tra nút "Thử lại" của từng khối gọi reload,
// và ô chọn tháng gửi cho hook một Dayjs của đúng tháng (hook tự định dạng YYYY-MM khi gọi API).
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import dayjs, { type Dayjs } from 'dayjs'
import { ToastProvider } from '@/shared/design-system'
import DashboardPage from './index'

const hook = vi.hoisted(() => ({
  reload: vi.fn(),
  refresh: vi.fn(),
  changePeriod: vi.fn(),
  setCustomRange: vi.fn(),
  setStaffMonth: vi.fn()
}))

vi.mock('@/shared/hook/useAuthenHook', () => ({
  default: () => ({ user: { fullName: 'Nguyễn Văn Chủ', username: 'owner', roles: ['ADMIN'] } })
}))

vi.mock('./hooks/use-dashboard', () => {
  const failed = (error: string) => ({ data: null, isLoading: false, error })
  return {
    default: () => ({
      period: 'THIS_MONTH',
      changePeriod: hook.changePeriod,
      customRange: null,
      setCustomRange: hook.setCustomRange,
      staffMonth: dayjs('2026-11-15'),
      setStaffMonth: hook.setStaffMonth,
      revenue: failed('Lỗi doanh thu'),
      inventory: failed('Lỗi tồn kho'),
      debts: failed('Lỗi công nợ'),
      chart: failed('Lỗi biểu đồ'),
      staffCost: failed('Lỗi chi phí'),
      isRefreshing: false,
      refresh: hook.refresh,
      reload: hook.reload
    })
  }
})

const block = (title: string) => screen.getByRole('heading', { name: title }).closest('section') as HTMLElement

const renderPage = () =>
  render(
    <ToastProvider>
      <DashboardPage />
    </ToastProvider>
  )

beforeEach(() => vi.clearAllMocks())

it.each([
  ['Doanh thu & lợi nhuận', 'Lỗi doanh thu'],
  ['Chi phí nhân sự', 'Lỗi chi phí'],
  ['Diễn biến doanh thu', 'Lỗi biểu đồ'],
  ['Phải trả nhà cung cấp', 'Lỗi công nợ'],
  ['Tồn kho', 'Lỗi tồn kho']
])('khối %s: hiện lỗi riêng và nút Thử lại gọi reload của hook', async (title, message) => {
  renderPage()
  const card = block(title)
  expect(within(card).getByText(message)).toBeInTheDocument()
  await userEvent.click(within(card).getByRole('button', { name: 'Thử lại' }))
  expect(hook.reload).toHaveBeenCalledTimes(1)
})

it('đổi tháng chi phí nhân sự gửi cho hook ngày đầu của tháng mới', async () => {
  renderPage()
  const input = screen.getByLabelText('Chọn tháng xem chi phí nhân sự')
  expect(input).toHaveValue('11/2026')
  await userEvent.clear(input)
  await userEvent.type(input, '10/2026')
  await userEvent.tab()
  expect(hook.setStaffMonth).toHaveBeenCalledTimes(1)
  const month = hook.setStaffMonth.mock.calls[0][0] as Dayjs
  expect(month.format('YYYY-MM')).toBe('2026-10')
})

it('đổi kỳ doanh thu gọi changePeriod của hook với mã kỳ', async () => {
  renderPage()
  await userEvent.selectOptions(screen.getByLabelText('Chọn kỳ thống kê doanh thu'), 'THIS_YEAR')
  expect(hook.changePeriod).toHaveBeenCalledWith('THIS_YEAR')
})

it('nút Làm mới dữ liệu gọi refresh của hook', async () => {
  renderPage()
  await userEvent.click(screen.getByRole('button', { name: 'Làm mới dữ liệu' }))
  expect(hook.refresh).toHaveBeenCalledTimes(1)
})
