// Test trang Bảng lương: mock payrollService, bọc ToastProvider + ConfirmProvider giống Root.tsx.
// Chỉ giả lập Date (không giả lập setTimeout) để "hôm nay" cố định là 15/11/2026 mà userEvent vẫn chạy bình thường.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { PayrollRow, PayrollStatus, PayrollTable } from '@/shared/types/payroll.type'
import PayrollsPage from './index'

const svc = vi.hoisted(() => ({
  getTable: vi.fn(),
  calculate: vi.fn(),
  updateRow: vi.fn(),
  approve: vi.fn(),
  markPaid: vi.fn()
}))

vi.mock('@/shared/services/payroll.service', () => ({ default: svc }))

const ROW_AN: PayrollRow = {
  id: 1,
  employeeId: 11,
  employeeCode: 'NV001',
  fullName: 'Nguyễn Văn An',
  baseSalary: 10000000,
  standardDays: 26,
  workDays: 26,
  attendanceSalary: 10000000,
  otHours: 4,
  otAmount: 300000,
  allowance: 500000,
  bonus: 1000000,
  totalIncome: 11800000,
  insuranceBase: 10000000,
  insuranceDeduction: 1050000,
  selfDeduction: 11000000,
  dependentDeduction: 0,
  dependentsCount: 0,
  probation: false,
  taxableIncome: 0,
  pitAmount: 0,
  otherDeduction: 0,
  netSalary: 10750000,
  status: 'DRAFT'
}

const ROW_BINH: PayrollRow = {
  ...ROW_AN,
  id: 2,
  employeeId: 12,
  employeeCode: 'NV002',
  fullName: 'Trần Thị Bình',
  baseSalary: 8000000,
  workDays: 24.5,
  attendanceSalary: 7538462,
  otHours: 0,
  otAmount: 0,
  allowance: 0,
  bonus: 0,
  totalIncome: 7538462,
  insuranceBase: 8000000,
  insuranceDeduction: 840000,
  selfDeduction: 0,
  probation: true,
  pitAmount: 0,
  otherDeduction: 100000,
  netSalary: 6598462
}

const tableOf = (rows: PayrollRow[], extra: Partial<PayrollTable> = {}): PayrollTable => ({
  period: '2026-11',
  standardDays: 26,
  locked: false,
  rows,
  totalNet: rows.reduce((sum, row) => sum + row.netSalary, 0),
  notes: [],
  ...extra
})

const withStatus = (status: PayrollStatus) => [ROW_AN, ROW_BINH].map((row) => ({ ...row, status }))

const ok = <T,>(data: T, message = 'OK') => Promise.resolve({ data: { code: 200, message, data } })
// Lỗi dạng axios để getErrorMessage lấy được câu tiếng Việt của backend
const apiError = (message: string) =>
  Promise.reject(
    Object.assign(new Error(message), { isAxiosError: true, response: { status: 400, data: { message } } })
  )

const renderPage = () =>
  render(
    <ToastProvider>
      <ConfirmProvider>
        <PayrollsPage />
      </ConfirmProvider>
    </ToastProvider>
  )

const rowOf = async (text: string) => (await screen.findByText(text)).closest('tr') as HTMLElement
const monthInput = () => screen.getByLabelText('Chọn kỳ lương')
const typeMonth = async (text: string) => {
  await userEvent.clear(monthInput())
  await userEvent.type(monthInput(), text)
  await userEvent.tab()
}

beforeEach(() => {
  vi.clearAllMocks()
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date(2026, 10, 15, 9, 0, 0))
  svc.getTable.mockImplementation(() => ok(tableOf([ROW_AN, ROW_BINH])))
})

afterEach(() => {
  vi.useRealTimers()
})

describe('kỳ lương', () => {
  it('tải tháng hiện tại rồi tải lại đúng dạng YYYY-MM khi gõ hoặc chọn tháng khác', async () => {
    renderPage()
    await rowOf('Nguyễn Văn An')
    expect(svc.getTable).toHaveBeenLastCalledWith('2026-11')
    expect(monthInput()).toHaveValue('11/2026')

    await typeMonth('09/2026')
    await waitFor(() => expect(svc.getTable).toHaveBeenLastCalledWith('2026-09'))

    await userEvent.click(screen.getByRole('button', { name: 'Chọn tháng' }))
    await userEvent.click(screen.getByRole('button', { name: 'Tháng 10/2026' }))
    await waitFor(() => expect(svc.getTable).toHaveBeenLastCalledWith('2026-10'))
    expect(monthInput()).toHaveValue('10/2026')
  })

  it('không cho chọn tháng tương lai, gõ sai thì báo lỗi và giữ kỳ đang xem', async () => {
    renderPage()
    await rowOf('Nguyễn Văn An')

    await typeMonth('12/2026')
    expect(await screen.findByText('Tháng nằm ngoài khoảng cho phép')).toBeInTheDocument()
    expect(monthInput()).toHaveValue('11/2026')

    await typeMonth('13/2026')
    expect(await screen.findByText('Tháng không hợp lệ, nhập theo dạng MM/YYYY')).toBeInTheDocument()
    expect(monthInput()).toHaveValue('11/2026')
    expect(svc.getTable).toHaveBeenCalledTimes(1)

    await userEvent.click(screen.getByRole('button', { name: 'Chọn tháng' }))
    expect(screen.getByRole('button', { name: 'Tháng 12/2026' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Tháng 8/2026' }))
    await waitFor(() => expect(svc.getTable).toHaveBeenLastCalledWith('2026-08'))
    expect(screen.queryByText('Tháng không hợp lệ, nhập theo dạng MM/YYYY')).not.toBeInTheDocument()
  })

  it('xóa trống ô tháng thì hiện lại kỳ đang xem, không tải lại', async () => {
    renderPage()
    await rowOf('Nguyễn Văn An')
    await userEvent.clear(monthInput())
    await userEvent.tab()
    expect(monthInput()).toHaveValue('11/2026')
    expect(svc.getTable).toHaveBeenCalledTimes(1)
  })
})

describe('bảng lương', () => {
  it('hiện các dòng, trạng thái và hàng tổng của cả bảng', async () => {
    const { container } = renderPage()
    const row = await rowOf('Nguyễn Văn An')
    expect(within(row).getByText('NV001')).toBeInTheDocument()
    expect(within(row).getByText('Bản nháp')).toBeInTheDocument()
    expect(within(row).getByText('26/26')).toBeInTheDocument()
    expect(within(await rowOf('Trần Thị Bình')).getByText('24,5/26')).toBeInTheDocument()

    const summary = screen.getByRole('region', { name: 'Tổng cộng bảng lương' })
    expect(summary).not.toBeNull()
    expect(summary).toHaveTextContent('2 nhân viên')
    // Tổng thu nhập, tổng khấu trừ (bảo hiểm + thuế + khác) và tổng thực nhận
    expect(summary).toHaveTextContent('19.338.462')
    expect(summary).toHaveTextContent('1.990.000')
    expect(summary).toHaveTextContent('17.348.462')
    expect(summary.closest('.sb-table-wrap')).toBeNull()
    const headings = within(container.querySelector('table')!).getAllByRole('columnheader')
    expect(headings.slice(0, 4).map((heading) => heading.textContent)).toEqual([
      'Nhân viên',
      'Tổng thu nhập',
      'Tổng khấu trừ',
      'Thực nhận'
    ])
  })

  it('tháng chưa tính lương hiện trạng thái trống với câu hướng dẫn cũ', async () => {
    svc.getTable.mockImplementation(() => ok(tableOf([], { notes: ['Chưa có dữ liệu chấm công tháng 11/2026'] })))
    renderPage()
    expect(await screen.findByText('Chưa có bảng lương cho tháng này')).toBeInTheDocument()
    expect(screen.getByText('Lưu ý khi tính lương')).toBeInTheDocument()
    expect(screen.getByText('Chưa có dữ liệu chấm công tháng 11/2026')).toBeInTheDocument()
    expect(screen.getAllByText('Chưa tính lương').length).toBeGreaterThan(0)
  })

  it('lỗi tải hiện cảnh báo và Thử lại gọi lại service', async () => {
    svc.getTable.mockImplementationOnce(() => apiError('Máy chủ đang bận'))
    renderPage()
    expect(await screen.findByText('Không tải được bảng lương')).toBeInTheDocument()
    expect(screen.getByText('Máy chủ đang bận')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
    await rowOf('Nguyễn Văn An')
    expect(svc.getTable).toHaveBeenCalledTimes(2)
  })

  it('xem chi tiết thu nhập và khấu trừ của một dòng', async () => {
    renderPage()
    const row = await rowOf('Trần Thị Bình')
    await userEvent.click(within(row).getByRole('button', { name: 'Xem chi tiết thu nhập và khấu trừ' }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText('Các khoản thu nhập')).toBeInTheDocument()
    expect(within(dialog).getByText('Các khoản khấu trừ')).toBeInTheDocument()
    expect(within(dialog).getByText('Cách tính thuế TNCN')).toBeInTheDocument()
    expect(within(dialog).getByText('Thử việc')).toBeInTheDocument()
    expect(within(dialog).getAllByText('6.598.462').length).toBeGreaterThan(0)
  })

  it('phân trang tại chỗ 10 dòng mỗi trang', async () => {
    const rows = Array.from({ length: 12 }, (_, index) => ({
      ...ROW_AN,
      id: index + 1,
      employeeCode: `NV${String(index + 1).padStart(3, '0')}`,
      fullName: `Nhân viên ${index + 1}`
    }))
    svc.getTable.mockImplementation(() => ok(tableOf(rows)))
    renderPage()
    await rowOf('Nhân viên 1')
    expect(screen.queryByText('Nhân viên 11')).not.toBeInTheDocument()
    expect(screen.getByText(/1–10 trong 12 nhân viên/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '2' }))
    expect(await screen.findByText('Nhân viên 11')).toBeInTheDocument()
    expect(screen.queryByText('Nhân viên 1')).not.toBeInTheDocument()
  })
})

describe('tính, duyệt và chi lương', () => {
  it('tháng chưa có dòng: Tính lương gọi service ngay, không hỏi', async () => {
    svc.getTable.mockImplementation(() => ok(tableOf([])))
    svc.calculate.mockImplementation(() => ok(tableOf([ROW_AN]), 'Đã tính lương tháng 11/2026'))
    renderPage()
    await screen.findByText('Chưa có bảng lương cho tháng này')
    await userEvent.click(screen.getByRole('button', { name: 'Tính lương' }))
    expect(svc.calculate).toHaveBeenCalledWith('2026-11')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(await screen.findByText('Đã tính lương tháng 11/2026')).toBeInTheDocument()
  })

  it('tính lại hỏi xác nhận với câu cũ; Hủy thì không gọi', async () => {
    svc.calculate.mockImplementation(() => ok(tableOf([ROW_AN]), 'Đã tính lại'))
    renderPage()
    await rowOf('Nguyễn Văn An')

    await userEvent.click(screen.getByRole('button', { name: 'Tính lại bảng lương' }))
    let dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText('Tính lại bảng lương?')).toBeInTheDocument()
    expect(
      within(dialog).getByText(
        'Công và các khoản tính tự động sẽ được cập nhật lại từ chấm công. Phụ cấp, thưởng và khấu trừ đã nhập tay vẫn được giữ nguyên.'
      )
    ).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Hủy' }))
    expect(svc.calculate).not.toHaveBeenCalled()

    await userEvent.click(screen.getByRole('button', { name: 'Tính lại bảng lương' }))
    dialog = await screen.findByRole('dialog')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tính lại' }))
    await waitFor(() => expect(svc.calculate).toHaveBeenCalledWith('2026-11'))
  })

  it('duyệt bảng nháp hỏi xác nhận rồi gọi approve và tải lại', async () => {
    svc.approve.mockImplementation(() => ok(tableOf(withStatus('APPROVED')), 'Đã duyệt bảng lương'))
    renderPage()
    await rowOf('Nguyễn Văn An')
    expect(screen.queryByRole('button', { name: 'Xác nhận chi lương' })).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Duyệt bảng lương' }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText('Duyệt bảng lương tháng này?')).toBeInTheDocument()
    expect(
      within(dialog).getByText(
        'Sau khi duyệt, bảng lương và dữ liệu chấm công cùng tháng sẽ bị khóa, không sửa được nữa.'
      )
    ).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Duyệt bảng lương' }))

    await waitFor(() => expect(svc.approve).toHaveBeenCalledWith('2026-11'))
    expect(await screen.findByText('Đã duyệt bảng lương')).toBeInTheDocument()
    await waitFor(() => expect(svc.getTable).toHaveBeenCalledTimes(2))
  })

  it('duyệt lỗi thì báo câu lỗi của máy chủ', async () => {
    svc.approve.mockImplementation(() => apiError('Còn nhân viên chưa chốt công'))
    renderPage()
    await rowOf('Nguyễn Văn An')
    await userEvent.click(screen.getByRole('button', { name: 'Duyệt bảng lương' }))
    await userEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Duyệt bảng lương' }))
    expect(await screen.findByText('Còn nhân viên chưa chốt công')).toBeInTheDocument()
  })

  it('bảng đã duyệt: xác nhận đã chi lương gọi markPaid, không sửa được dòng', async () => {
    svc.getTable.mockImplementation(() => ok(tableOf(withStatus('APPROVED'), { locked: true })))
    svc.markPaid.mockImplementation(() => ok(tableOf(withStatus('PAID')), 'Đã chi lương'))
    renderPage()
    const row = await rowOf('Nguyễn Văn An')
    expect(within(row).getByRole('button', { name: 'Sửa dòng lương' })).toBeDisabled()
    expect(screen.getByText('Đã khóa sổ')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Tính lại bảng lương' })).toBeDisabled()
    expect(screen.queryByRole('button', { name: 'Duyệt bảng lương' })).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Xác nhận chi lương' }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText('Xác nhận đã chi lương?')).toBeInTheDocument()
    expect(
      within(dialog).getByText(
        'Bảng lương sẽ chuyển sang trạng thái Đã chi lương. Chỉ xác nhận sau khi đã chuyển tiền cho nhân viên.'
      )
    ).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Xác nhận đã chi' }))
    await waitFor(() => expect(svc.markPaid).toHaveBeenCalledWith('2026-11'))
  })

  it('bảng đã chi hiện nhãn hoàn tất, không còn nút duyệt hay chi', async () => {
    svc.getTable.mockImplementation(() => ok(tableOf(withStatus('PAID'), { locked: true })))
    renderPage()
    await rowOf('Nguyễn Văn An')
    expect(screen.getByText('Bảng lương đã chi xong')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Duyệt bảng lương' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Xác nhận chi lương' })).not.toBeInTheDocument()
  })
})

describe('sửa dòng lương', () => {
  const openEdit = async (name = 'Nguyễn Văn An') => {
    const row = await rowOf(name)
    await userEvent.click(within(row).getByRole('button', { name: 'Sửa dòng lương' }))
    return screen.findByRole('dialog')
  }

  it('điền sẵn giá trị cũ và báo lỗi bắt buộc đúng câu cũ', async () => {
    renderPage()
    const dialog = await openEdit()
    expect(within(dialog).getByText('Sửa lương · Nguyễn Văn An')).toBeInTheDocument()
    const allowance = within(dialog).getByLabelText(/Phụ cấp/)
    const bonus = within(dialog).getByLabelText(/Thưởng/)
    const other = within(dialog).getByLabelText(/Khấu trừ khác/)
    expect(allowance).toHaveValue('500.000')
    expect(bonus).toHaveValue('1.000.000')
    expect(other).toHaveValue('0')

    await userEvent.clear(allowance)
    await userEvent.clear(bonus)
    await userEvent.clear(other)
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))
    expect(await within(dialog).findByText('Nhập phụ cấp')).toBeInTheDocument()
    expect(within(dialog).getByText('Nhập thưởng')).toBeInTheDocument()
    expect(within(dialog).getByText('Nhập khấu trừ khác')).toBeInTheDocument()
    expect(svc.updateRow).not.toHaveBeenCalled()
  })

  it('gõ sai số tiền thì báo lỗi và khóa nút lưu', async () => {
    renderPage()
    const dialog = await openEdit()
    const bonus = within(dialog).getByLabelText(/Thưởng/)
    await userEvent.clear(bonus)
    await userEvent.type(bonus, 'abc')
    await userEvent.tab()
    expect(await within(dialog).findByText('Giá trị không hợp lệ')).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: 'Lưu thay đổi' })).toBeDisabled()
    expect(svc.updateRow).not.toHaveBeenCalled()

    await userEvent.clear(bonus)
    await userEvent.type(bonus, '200000')
    await userEvent.tab()
    expect(within(dialog).getByRole('button', { name: 'Lưu thay đổi' })).toBeEnabled()
  })

  it('lưu gửi đúng ba khoản dạng số rồi đóng hộp và tải lại', async () => {
    svc.updateRow.mockImplementation(() => ok({ ...ROW_AN, allowance: 700000 }, 'Đã cập nhật dòng lương'))
    renderPage()
    const dialog = await openEdit()
    const allowance = within(dialog).getByLabelText(/Phụ cấp/)
    const other = within(dialog).getByLabelText(/Khấu trừ khác/)
    await userEvent.clear(allowance)
    await userEvent.type(allowance, '700000')
    await userEvent.clear(other)
    await userEvent.type(other, '50.000')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))

    await waitFor(() =>
      expect(svc.updateRow).toHaveBeenCalledWith(1, { allowance: 700000, bonus: 1000000, otherDeduction: 50000 })
    )
    expect(await screen.findByText('Đã cập nhật dòng lương')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    await waitFor(() => expect(svc.getTable).toHaveBeenCalledTimes(2))
  })

  it('lưu lỗi thì giữ hộp mở và báo câu lỗi', async () => {
    svc.updateRow.mockImplementation(() => apiError('Khấu trừ khác vượt quá giới hạn'))
    renderPage()
    const dialog = await openEdit()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))
    expect(await screen.findByText('Khấu trừ khác vượt quá giới hạn')).toBeInTheDocument()
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    expect(svc.updateRow).toHaveBeenCalledWith(1, { allowance: 500000, bonus: 1000000, otherDeduction: 0 })
  })
})
