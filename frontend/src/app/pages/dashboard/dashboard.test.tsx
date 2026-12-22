// Test Trang chủ (Dashboard): mock dashboardService và useAuthenHook, dùng hook useDashboard thật.
// Chỉ giả lập Date để "hôm nay" cố định là 15/11/2026 mà userEvent vẫn chạy bình thường.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { ToastProvider } from '@/shared/design-system'
import type { RoleCode } from '@/shared/types/auth.type'
import type {
  DebtSummary,
  InventorySummary,
  RevenueChart,
  RevenueSummary,
  StaffCost
} from '@/shared/types/dashboard.type'
import DashboardPage from './index'

const svc = vi.hoisted(() => ({
  getRevenue: vi.fn(),
  getInventory: vi.fn(),
  getDebts: vi.fn(),
  getRevenueChart: vi.fn(),
  getStaffCost: vi.fn(),
  refresh: vi.fn()
}))

const auth = vi.hoisted(() => ({
  user: { fullName: 'Nguyễn Văn Chủ', username: 'owner', roles: ['OWNER'] as string[] } as {
    fullName: string
    username: string
    roles: string[]
  } | null
}))

vi.mock('@/shared/services/dashboard.service', () => ({ default: svc }))
vi.mock('@/shared/hook/useAuthenHook', () => ({ default: () => ({ user: auth.user }) }))

// recharts dùng ResizeObserver, jsdom không có
class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}
vi.stubGlobal('ResizeObserver', ResizeObserverStub)

const REVENUE: RevenueSummary = {
  period: 'THIS_MONTH',
  fromDate: '2026-11-01',
  toDate: '2026-11-15',
  revenue: 125_500_000,
  cogs: 70_000_000,
  staffCost: 20_000_000,
  profit: 35_500_000,
  orderCount: 42,
  previous: { fromDate: '2026-10-01', toDate: '2026-10-15', revenue: 100_000_000, profit: 30_000_000, orderCount: 30 },
  revenueIncludesVat: false,
  vatMethod: 'DEDUCTION'
}

const INVENTORY: InventorySummary = {
  totalValue: 350_000_000,
  lowStockCount: 1,
  lowStockItems: [
    { variantId: 1, sku: 'AT-001-M', variantName: 'Size M', productName: 'Áo thun cổ tròn', stock: 2, minimumStock: 5 }
  ]
}

const DEBTS: DebtSummary = {
  totalPayable: 80_000_000,
  payableCount: 3,
  payableOverdue: 20_000_000,
  supplierCount: 1,
  topSuppliers: [
    {
      id: 1,
      code: 'NCC001',
      name: 'Công ty Minh Phát',
      totalDebt: 80_000_000,
      overdueDebt: 20_000_000,
      openingBalance: 50_000_000,
      orderDebt: 30_000_000
    }
  ]
}

const CHART: RevenueChart = {
  days: 15,
  granularity: 'DAY',
  fromDate: '2026-11-01',
  toDate: '2026-11-15',
  totalRevenue: 125_500_000,
  totalProfit: 35_500_000,
  totalOrders: 42,
  points: [
    { date: '2026-11-01', revenue: 10_000_000, profit: 3_000_000, orderCount: 4 },
    { date: '2026-11-02', revenue: 12_000_000, profit: 4_000_000, orderCount: 5 }
  ],
  revenueIncludesVat: false,
  vatMethod: 'DEDUCTION'
}

const STAFF: StaffCost = { month: '2026-11', employeeCount: 8, totalCost: 20_000_000, estimated: true }

const ok = <T,>(data: T, message = 'OK') => Promise.resolve({ data: { code: 200, message, data } })
const apiError = (message: string) =>
  Promise.reject(
    Object.assign(new Error(message), { isAxiosError: true, response: { status: 500, data: { message } } })
  )
const pending = () => new Promise(() => {})

const renderPage = () =>
  render(
    <MemoryRouter>
      <ToastProvider>
        <DashboardPage />
      </ToastProvider>
    </MemoryRouter>
  )

// Mỗi khối là một section có tiêu đề h2; KPI không lồng trong Card.
const block = (title: string) => screen.getByRole('heading', { name: title }).closest('section') as HTMLElement

const BLOCK = {
  revenue: 'Doanh thu & lợi nhuận',
  staff: 'Chi phí nhân sự',
  chart: 'Diễn biến doanh thu',
  debts: 'Phải trả nhà cung cấp',
  inventory: 'Tồn kho'
} as const

const resolveAll = () => {
  svc.getRevenue.mockImplementation(() => ok(REVENUE))
  svc.getInventory.mockImplementation(() => ok(INVENTORY))
  svc.getDebts.mockImplementation(() => ok(DEBTS))
  svc.getRevenueChart.mockImplementation(() => ok(CHART))
  svc.getStaffCost.mockImplementation(() => ok(STAFF))
}

const waitLoaded = async () => {
  await within(block(BLOCK.debts)).findByText('Công ty Minh Phát')
  await within(block(BLOCK.inventory)).findByText('Áo thun cổ tròn')
}

beforeEach(() => {
  vi.clearAllMocks()
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date(2026, 10, 15, 9, 0, 0))
  auth.user = { fullName: 'Nguyễn Văn Chủ', username: 'owner', roles: ['OWNER'] }
  resolveAll()
})

afterEach(() => {
  vi.useRealTimers()
})

describe('quyền xem', () => {
  it('vai trò không phải ADMIN/OWNER thấy trang chủ theo vai trò, không gọi API', () => {
    auth.user = { fullName: 'Trần Bán Hàng', username: 'sales', roles: ['SALES_STAFF' satisfies RoleCode] }
    renderPage()
    expect(screen.getByRole('heading', { name: 'Xin chào Trần Bán Hàng' })).toBeInTheDocument()
    expect(screen.getByText('Nhân viên bán hàng')).toBeInTheDocument()
    expect(screen.getByText(/15\/11\/2026/)).toBeInTheDocument()
    const work = screen.getByRole('region', { name: 'Nghiệp vụ của bạn' })
    expect(
      within(work)
        .getAllByRole('link')
        .map((link) => link.getAttribute('href'))
    ).toEqual(['/invoices', '/customers', '/leave-requests'])
    expect(within(work).getByRole('link', { name: /Hóa đơn bán hàng/ })).toBeInTheDocument()
    expect(within(work).queryByText('Sản phẩm')).not.toBeInTheDocument()
    const utilities = screen.getByRole('region', { name: 'Tiện ích chung' })
    expect(
      within(utilities)
        .getAllByRole('link')
        .map((link) => link.getAttribute('href'))
    ).toEqual(['/assistant', '/legal'])
    expect(svc.getRevenue).not.toHaveBeenCalled()
    expect(svc.getStaffCost).not.toHaveBeenCalled()
  })
})

describe('trạng thái tải', () => {
  it('mỗi khối hiện khung đang tải riêng', () => {
    Object.values(svc).forEach((fn) => fn.mockImplementation(pending))
    renderPage()
    expect(within(block(BLOCK.revenue)).getByRole('status', { name: 'Đang tải doanh thu' })).toBeInTheDocument()
    expect(within(block(BLOCK.staff)).getByRole('status', { name: 'Đang tải chi phí nhân sự' })).toBeInTheDocument()
    expect(within(block(BLOCK.chart)).getByRole('status', { name: 'Đang tải biểu đồ doanh thu' })).toBeInTheDocument()
    expect(within(block(BLOCK.debts)).getByRole('status', { name: 'Đang tải công nợ' })).toBeInTheDocument()
    expect(within(block(BLOCK.inventory)).getByRole('status', { name: 'Đang tải tồn kho' })).toBeInTheDocument()
  })
})

describe('số liệu', () => {
  it('hiện tiêu đề, lời chào và ngày hôm nay', async () => {
    renderPage()
    expect(screen.getByRole('heading', { name: 'Tổng quan doanh nghiệp' })).toBeInTheDocument()
    expect(screen.getByText(/Nguyễn Văn Chủ/)).toBeInTheDocument()
    expect(screen.getByText(/15\/11\/2026/)).toBeInTheDocument()
    await waitLoaded()
  })

  it('thẻ doanh thu hiện số tiền rút gọn và so sánh kỳ trước', async () => {
    renderPage()
    const card = block(BLOCK.revenue)
    expect(await within(card).findByText('125,5 tr')).toBeInTheDocument()
    expect(within(card).getByText('35,5 tr')).toBeInTheDocument()
    expect(within(card).getByText('70 tr')).toBeInTheDocument()
    expect(within(card).getByText('20 tr')).toBeInTheDocument()
    expect(within(card).getByText('42 đơn hoàn tất')).toBeInTheDocument()
    expect(within(card).getByText('Biên lợi nhuận 28,3%')).toBeInTheDocument()
    expect(within(card).getByText('25,5% so với kỳ trước')).toBeInTheDocument()
    expect(within(card).getByText('+5.500.000 đ so với kỳ trước')).toBeInTheDocument()
    expect(within(card).getByText('01/11/2026 – 15/11/2026')).toBeInTheDocument()
    await waitLoaded()
  })

  it('doanh thu có dấu * và ghi chú gồm hay chưa gồm VAT theo phương pháp kê khai GTGT', async () => {
    renderPage()
    const card = block(BLOCK.revenue)
    expect(await within(card).findByText('Doanh thu *')).toBeInTheDocument()
    expect(
      within(card).getByText(/\* Doanh thu chưa gồm thuế GTGT \(kê khai theo phương pháp khấu trừ/)
    ).toBeInTheDocument()
    const chart = block(BLOCK.chart)
    expect(within(chart).getByText('Doanh thu *')).toBeInTheDocument()
    expect(
      within(chart).getByText(/\* Doanh thu chưa gồm thuế GTGT \(kê khai theo phương pháp khấu trừ/)
    ).toBeInTheDocument()
    await waitLoaded()
  })

  it('phương pháp trực tiếp trên doanh thu: ghi chú doanh thu đã gồm VAT; chưa khai thì nhắc cập nhật hồ sơ thuế', async () => {
    svc.getRevenue.mockImplementation(() => ok({ ...REVENUE, revenueIncludesVat: true, vatMethod: 'DIRECT' }))
    svc.getRevenueChart.mockImplementation(() => ok({ ...CHART, revenueIncludesVat: false, vatMethod: 'UNKNOWN' }))
    renderPage()
    expect(
      await within(block(BLOCK.revenue)).findByText(
        /\* Doanh thu đã gồm thuế GTGT \(kê khai theo phương pháp trực tiếp/
      )
    ).toBeInTheDocument()
    expect(
      await within(block(BLOCK.chart)).findByText(/Hồ sơ thuế chưa chọn phương pháp tính thuế GTGT/)
    ).toBeInTheDocument()
    await waitLoaded()
  })

  it('thẻ chi phí nhân sự hiện tổng rút gọn, số nhân viên và nhãn tạm tính', async () => {
    renderPage()
    const card = block(BLOCK.staff)
    expect(await within(card).findByText('Tạm tính')).toBeInTheDocument()
    expect(within(card).getByText('20 tr')).toBeInTheDocument()
    expect(within(card).getByText('8')).toBeInTheDocument()
    expect(within(card).getByText('11/2026')).toBeInTheDocument()
    await waitLoaded()
  })

  it('biểu đồ hiện tổng doanh thu, lợi nhuận, số hóa đơn và số ngày', async () => {
    renderPage()
    const card = block(BLOCK.chart)
    expect(await within(card).findByText('42 hóa đơn')).toBeInTheDocument()
    expect(within(card).getByText('15 ngày')).toBeInTheDocument()
    expect(within(card).getByText('01/11/2026 – 15/11/2026 · theo ngày')).toBeInTheDocument()
    expect(within(card).getByText('125.500.000 đ')).toBeInTheDocument()
    await waitLoaded()
  })

  it('kỳ chỉ có một điểm hiển thị số liệu ngày đó thay cho biểu đồ xu hướng', async () => {
    svc.getRevenueChart.mockImplementation(() => ok({ ...CHART, points: [CHART.points[0]] }))
    renderPage()
    const card = block(BLOCK.chart)
    expect(await within(card).findByText(/Chỉ có một điểm dữ liệu trong kỳ/)).toBeInTheDocument()
    expect(within(card).getByText('01/11/2026')).toBeInTheDocument()
    expect(within(card).getByText('10.000.000')).toBeInTheDocument()
    expect(within(card).getByText('3.000.000')).toBeInTheDocument()
    // Tổng kỳ vẫn hiện độc lập với giá trị của điểm dữ liệu.
    expect(within(card).getByText('125.500.000 đ')).toBeInTheDocument()
    await waitLoaded()
  })

  it('công nợ hiện tổng phải trả, tỷ lệ quá hạn và nhà cung cấp', async () => {
    renderPage()
    const card = block(BLOCK.debts)
    expect(await within(card).findByText('Công ty Minh Phát')).toBeInTheDocument()
    expect(within(card).getByText('80 tr')).toBeInTheDocument()
    expect(within(card).getByText('25% tổng phải trả')).toBeInTheDocument()
    expect(within(card).getByRole('progressbar')).toHaveAttribute('aria-valuenow', '25')
    expect(within(card).getByText('3 phiếu nhập còn nợ')).toBeInTheDocument()
    expect(within(card).getByText('1 nhà cung cấp')).toBeInTheDocument()
    await waitLoaded()
  })

  it('tồn kho hiện tổng giá trị và biến thể sắp hết', async () => {
    renderPage()
    const card = block(BLOCK.inventory)
    expect(await within(card).findByText('Áo thun cổ tròn')).toBeInTheDocument()
    expect(within(card).getByText('350 tr')).toBeInTheDocument()
    expect(within(card).getByText('1 biến thể sắp hết')).toBeInTheDocument()
    expect(within(card).getByText(/AT-001-M/)).toBeInTheDocument()
    expect(within(card).getByText('tối thiểu 5')).toBeInTheDocument()
    await waitLoaded()
  })
})

describe('lỗi riêng từng khối', () => {
  it.each([
    ['getRevenue', BLOCK.revenue, 'Không tải được doanh thu'],
    ['getStaffCost', BLOCK.staff, 'Không tải được chi phí nhân sự'],
    ['getRevenueChart', BLOCK.chart, 'Không tải được biểu đồ doanh thu'],
    ['getDebts', BLOCK.debts, 'Không tải được công nợ'],
    ['getInventory', BLOCK.inventory, 'Không tải được tồn kho']
  ] as const)('%s lỗi: chỉ khối đó báo lỗi, bấm Thử lại thì tải lại', async (method, title, errorTitle) => {
    svc[method].mockImplementationOnce(() => apiError('Máy chủ đang bận'))
    renderPage()
    const card = block(title)
    expect(await within(card).findByText(errorTitle)).toBeInTheDocument()
    expect(within(card).getByText('Máy chủ đang bận')).toBeInTheDocument()

    // Các khối khác vẫn hiện số liệu, không có câu lỗi nào khác
    await waitFor(() => expect(screen.getAllByRole('button', { name: 'Thử lại' })).toHaveLength(1))

    const callsBefore = svc[method].mock.calls.length
    await userEvent.click(within(card).getByRole('button', { name: 'Thử lại' }))
    await waitFor(() => expect(svc[method].mock.calls.length).toBe(callsBefore + 1))
    await waitFor(() => expect(within(card).queryByText(errorTitle)).not.toBeInTheDocument())
  })
})

describe('chọn tháng chi phí nhân sự', () => {
  const monthInput = () => screen.getByLabelText('Chọn tháng xem chi phí nhân sự')

  it('tải tháng hiện tại dạng YYYY-MM rồi tải lại khi gõ tháng khác', async () => {
    renderPage()
    await waitLoaded()
    expect(svc.getStaffCost).toHaveBeenLastCalledWith('2026-11')
    expect(monthInput()).toHaveValue('11/2026')

    await userEvent.clear(monthInput())
    await userEvent.type(monthInput(), '09/2026')
    await userEvent.tab()
    await waitFor(() => expect(svc.getStaffCost).toHaveBeenLastCalledWith('2026-09'))
  })

  it('chọn tháng trên lưới cũng tải lại đúng dạng YYYY-MM', async () => {
    renderPage()
    await waitLoaded()
    await userEvent.click(within(block(BLOCK.staff)).getByRole('button', { name: 'Chọn tháng' }))
    await userEvent.click(screen.getByRole('button', { name: 'Tháng 3/2026' }))
    await waitFor(() => expect(svc.getStaffCost).toHaveBeenLastCalledWith('2026-03'))
  })

  it('gõ sai thì báo lỗi, không gọi lại API và giữ tháng đang xem', async () => {
    renderPage()
    await waitLoaded()
    const calls = svc.getStaffCost.mock.calls.length
    await userEvent.clear(monthInput())
    await userEvent.type(monthInput(), '13/2026')
    await userEvent.tab()
    expect(await screen.findByText('Tháng không hợp lệ, nhập theo dạng MM/YYYY')).toBeInTheDocument()
    expect(svc.getStaffCost.mock.calls.length).toBe(calls)
    expect(monthInput()).toHaveValue('11/2026')
  })
})

describe('chọn kỳ doanh thu', () => {
  const periodSelect = () => screen.getByLabelText('Chọn kỳ thống kê doanh thu')

  it('giữ đủ các kỳ theo ba nhóm, mặc định Tháng này', async () => {
    renderPage()
    await waitLoaded()
    expect(periodSelect()).toHaveValue('THIS_MONTH')
    const groups = Array.from(periodSelect().querySelectorAll('optgroup')).map((g) => ({
      label: g.label,
      options: Array.from(g.querySelectorAll('option')).map((o) => `${o.value}:${o.textContent}`)
    }))
    expect(groups).toEqual([
      {
        label: 'Kỳ hiện tại',
        options: [
          'TODAY:Hôm nay',
          'THIS_WEEK:Tuần này',
          'THIS_MONTH:Tháng này',
          'THIS_QUARTER:Quý này',
          'THIS_YEAR:Năm nay'
        ]
      },
      {
        label: 'Kỳ trước',
        options: [
          'YESTERDAY:Hôm qua',
          'LAST_WEEK:Tuần trước',
          'LAST_MONTH:Tháng trước',
          'LAST_QUARTER:Quý trước',
          'LAST_YEAR:Năm trước'
        ]
      },
      { label: 'Khác', options: ['CUSTOM:Tùy chọn khoảng ngày'] }
    ])
    expect(svc.getRevenue).toHaveBeenLastCalledWith({ period: 'THIS_MONTH' })
    expect(svc.getRevenueChart).toHaveBeenLastCalledWith({ period: 'THIS_MONTH' })
  })

  it('đổi kỳ thì thẻ doanh thu và biểu đồ cùng tải lại theo kỳ mới', async () => {
    renderPage()
    await waitLoaded()
    await userEvent.selectOptions(periodSelect(), 'LAST_MONTH')
    await waitFor(() => expect(svc.getRevenue).toHaveBeenLastCalledWith({ period: 'LAST_MONTH' }))
    expect(svc.getRevenueChart).toHaveBeenLastCalledWith({ period: 'LAST_MONTH' })
    expect(screen.queryByLabelText('Từ ngày')).not.toBeInTheDocument()
  })

  it('Tùy chọn khoảng ngày: mặc định 30 ngày gần nhất, sửa khoảng thì gửi from/to YYYY-MM-DD', async () => {
    renderPage()
    await waitLoaded()
    await userEvent.selectOptions(periodSelect(), 'CUSTOM')
    await waitFor(() =>
      expect(svc.getRevenue).toHaveBeenLastCalledWith({ period: 'CUSTOM', from: '2026-10-17', to: '2026-11-15' })
    )
    expect(svc.getRevenueChart).toHaveBeenLastCalledWith({ period: 'CUSTOM', from: '2026-10-17', to: '2026-11-15' })
    expect(screen.getByLabelText('Từ ngày')).toHaveValue('17/10/2026')
    expect(screen.getByLabelText('Đến ngày')).toHaveValue('15/11/2026')
    expect(screen.getByText('Tối đa 366 ngày.')).toBeInTheDocument()

    await userEvent.clear(screen.getByLabelText('Từ ngày'))
    await userEvent.type(screen.getByLabelText('Từ ngày'), '01/10/2026')
    await userEvent.tab()
    await waitFor(() =>
      expect(svc.getRevenue).toHaveBeenLastCalledWith({ period: 'CUSTOM', from: '2026-10-01', to: '2026-11-15' })
    )
    expect(svc.getRevenueChart).toHaveBeenLastCalledWith({ period: 'CUSTOM', from: '2026-10-01', to: '2026-11-15' })
  })

  it('Tùy chọn khoảng ngày: ngày sau hôm nay bị từ chối, không gọi API', async () => {
    renderPage()
    await waitLoaded()
    await userEvent.selectOptions(periodSelect(), 'CUSTOM')
    await waitFor(() => expect(svc.getRevenue).toHaveBeenLastCalledWith(expect.objectContaining({ period: 'CUSTOM' })))
    const calls = svc.getRevenue.mock.calls.length

    await userEvent.clear(screen.getByLabelText('Đến ngày'))
    await userEvent.type(screen.getByLabelText('Đến ngày'), '20/11/2026')
    await userEvent.tab()
    expect(await screen.findByText('Ngày nằm ngoài khoảng cho phép')).toBeInTheDocument()
    expect(svc.getRevenue.mock.calls.length).toBe(calls)
    expect(screen.getByLabelText('Đến ngày')).toHaveValue('15/11/2026')
  })
})

describe('làm mới dữ liệu', () => {
  it('xóa cache rồi tải lại toàn bộ, báo câu của backend', async () => {
    svc.refresh.mockImplementation(() => ok(null, 'Đã làm mới số liệu dashboard'))
    renderPage()
    await waitLoaded()
    const calls = svc.getInventory.mock.calls.length
    await userEvent.click(screen.getByRole('button', { name: 'Làm mới dữ liệu' }))
    expect(await screen.findByText('Đã làm mới số liệu dashboard')).toBeInTheDocument()
    expect(svc.refresh).toHaveBeenCalledTimes(1)
    await waitFor(() => expect(svc.getInventory.mock.calls.length).toBe(calls + 1))
  })
})
