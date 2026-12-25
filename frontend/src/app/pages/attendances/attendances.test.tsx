// Test trang Chấm công: mock attendanceService, bọc ToastProvider + ConfirmProvider + LoadingProvider giống Root.tsx.
// Chỉ giả lập Date để "hôm nay" cố định là 15/11/2026 mà userEvent vẫn chạy bình thường.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import dayjs from 'dayjs'
import { LoadingProvider } from '@/shared/context/LoadingContext'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type {
  AttendanceCell,
  AttendanceImportPreview,
  AttendanceRow,
  AttendanceTable,
  DayOfWeekCode
} from '@/shared/types/attendance.type'
import AttendancePage from './index'

const svc = vi.hoisted(() => ({
  getTable: vi.fn(),
  saveManual: vi.fn(),
  updateStandardDays: vi.fn(),
  updateWeeklyRest: vi.fn(),
  updateHolidays: vi.fn(),
  getHolidaySuggestions: vi.fn(),
  downloadTemplate: vi.fn(),
  previewImport: vi.fn(),
  confirmImport: vi.fn()
}))

vi.mock('@/shared/services/attendance.service', () => ({ default: svc }))

const JS_DAY_CODES: DayOfWeekCode[] = ['SUNDAY', 'MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY']

// Ô công của một tháng: chủ nhật nghỉ hằng tuần, ngày thường trước 15 có 1 công
const buildCells = (month: string, holidayDates: string[] = []): AttendanceCell[] => {
  const first = dayjs(`${month}-01`)
  return Array.from({ length: first.daysInMonth() }, (_, index) => {
    const date = first.add(index, 'day')
    const dateStr = date.format('YYYY-MM-DD')
    const dayType = holidayDates.includes(dateStr)
      ? 'HOLIDAY'
      : JS_DAY_CODES[date.day()] === 'SUNDAY'
        ? 'WEEKLY_REST'
        : 'NORMAL'
    return {
      date: dateStr,
      workAmount: dayType === 'NORMAL' && date.date() < 15 ? 1 : null,
      otHours: null,
      status: null,
      checkIn: null,
      checkOut: null,
      lateMinutes: 0,
      earlyLeaveMinutes: 0,
      dayType
    }
  })
}

const rowOf = (code: string, name: string, month: string): AttendanceRow => ({
  employeeId: code === 'NV001' ? 1 : 2,
  employeeCode: code,
  fullName: name,
  cells: buildCells(month),
  totalWork: 11,
  totalOt: 2,
  leaveDays: 0,
  absentDays: 0
})

const tableOf = (month: string, extra: Partial<AttendanceTable> = {}): AttendanceTable => ({
  month,
  daysInMonth: dayjs(`${month}-01`).daysInMonth(),
  locked: false,
  standardDays: 25,
  weeklyRestDays: ['SUNDAY'],
  holidays: [],
  rows: [rowOf('NV001', 'Nguyễn Văn An', month), rowOf('NV002', 'Trần Thị Bình', month)],
  ...extra
})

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
        <LoadingProvider>
          <AttendancePage />
        </LoadingProvider>
      </ConfirmProvider>
    </ToastProvider>
  )

const dayButton = (label: string) => screen.findByRole('button', { name: `Ngày ${label}` })
const monthInput = () => screen.getByLabelText('Chọn tháng chấm công')
const typeMonth = async (text: string) => {
  await userEvent.clear(monthInput())
  await userEvent.type(monthInput(), text)
  await userEvent.tab()
}
const saveButton = () => screen.getByRole('button', { name: 'Lưu chấm công' })
const typeInto = async (input: HTMLElement, text: string) => {
  await userEvent.clear(input)
  if (text) await userEvent.type(input, text)
  await userEvent.tab()
}

it('chặn nhập công và OT ngày tương lai ở cả lịch và bảng công', async () => {
  renderPage()
  expect(await dayButton('16/11/2026')).toBeDisabled()
  expect(await dayButton('15/11/2026')).toBeEnabled()
  await userEvent.click(await dayButton('16/11/2026'))
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Bảng công' }))
  expect(screen.getByLabelText('Công ngày 16/11 của NV001')).toBeDisabled()
  expect(screen.getByLabelText('OT ngày 16/11 của NV001')).toBeDisabled()
  expect(screen.getByLabelText('Công ngày 05/11 của NV001')).toBeEnabled()
  expect(svc.saveManual).not.toHaveBeenCalled()
})

beforeEach(() => {
  vi.clearAllMocks()
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date(2026, 10, 15, 9, 0, 0))
  svc.getTable.mockImplementation((month: string) => ok(tableOf(month)))
  svc.getHolidaySuggestions.mockImplementation(() => ok([]))
})

afterEach(() => {
  vi.useRealTimers()
})

describe('chọn tháng', () => {
  it('tải tháng hiện tại, đổi tháng bằng gõ, lưới tháng và nút trước/sau thì tải lại đúng dạng YYYY-MM', async () => {
    renderPage()
    await dayButton('05/11/2026')
    expect(svc.getTable).toHaveBeenLastCalledWith('2026-11')
    expect(svc.getHolidaySuggestions).toHaveBeenLastCalledWith('2026-11')
    expect(monthInput()).toHaveValue('11/2026')

    await typeMonth('09/2026')
    await waitFor(() => expect(svc.getTable).toHaveBeenLastCalledWith('2026-09'))
    expect(svc.getHolidaySuggestions).toHaveBeenLastCalledWith('2026-09')
    await dayButton('05/09/2026')

    await userEvent.click(screen.getByRole('button', { name: 'Chọn tháng' }))
    await userEvent.click(screen.getByRole('button', { name: 'Tháng 10/2026' }))
    await waitFor(() => expect(svc.getTable).toHaveBeenLastCalledWith('2026-10'))
    expect(monthInput()).toHaveValue('10/2026')

    await userEvent.click(screen.getByRole('button', { name: 'Tháng sau' }))
    await waitFor(() => expect(svc.getTable).toHaveBeenLastCalledWith('2026-11'))
    expect(monthInput()).toHaveValue('11/2026')

    await userEvent.click(screen.getByRole('button', { name: 'Tháng trước' }))
    await waitFor(() => expect(svc.getTable).toHaveBeenLastCalledWith('2026-10'))
  })

  it('gõ tháng sai thì báo lỗi, giữ tháng đang xem và không tải lại', async () => {
    renderPage()
    await dayButton('05/11/2026')
    const calls = svc.getTable.mock.calls.length

    await typeMonth('13/2026')
    expect(await screen.findByText('Tháng không hợp lệ, nhập theo dạng MM/YYYY')).toBeInTheDocument()
    expect(monthInput()).toHaveValue('11/2026')
    expect(svc.getTable).toHaveBeenCalledTimes(calls)
  })
})

describe('lịch tháng', () => {
  it('bấm một ngày mở Popover, đổi loại ngày thành nghỉ phép; Esc chỉ đóng Popover và giữ thay đổi', async () => {
    svc.saveManual.mockImplementation(() => ok(tableOf('2026-11'), 'Đã lưu chấm công'))
    renderPage()
    await userEvent.click(await dayButton('05/11/2026'))

    const popover = await screen.findByRole('dialog')
    expect(within(popover).getByText('T5, 05/11/2026')).toBeInTheDocument()
    await userEvent.click(within(popover).getByRole('button', { name: 'Nghỉ phép (hưởng lương)' }))
    expect(within(popover).getByRole('button', { name: 'Nghỉ phép (hưởng lương)' })).toHaveAttribute(
      'aria-pressed',
      'true'
    )
    expect(within(popover).getByText('Nghỉ phép hưởng nguyên lương, không cần nhập công/OT.')).toBeInTheDocument()

    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(screen.getByText('Chấm công')).toBeInTheDocument()
    expect(screen.getByText('Có 1 ô chưa lưu')).toBeInTheDocument()

    await userEvent.click(saveButton())
    await waitFor(() =>
      expect(svc.saveManual).toHaveBeenCalledWith({
        month: '2026-11',
        items: [{ employeeCode: 'NV001', workDate: '2026-11-05', workAmount: 0, otHours: 0, status: 'LEAVE' }]
      })
    )
    expect(await screen.findByText('Đã lưu chấm công')).toBeInTheDocument()
  })

  it('đổi nhân viên trên lịch thì sửa ô của nhân viên đó', async () => {
    svc.saveManual.mockImplementation(() => ok(tableOf('2026-11')))
    renderPage()
    await dayButton('05/11/2026')

    await userEvent.click(screen.getByLabelText('Chọn nhân viên'))
    await userEvent.click(await screen.findByRole('option', { name: 'NV002 — Trần Thị Bình' }))
    await userEvent.click(await dayButton('13/11/2026'))
    await userEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: '1 công' }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Xong' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())

    await userEvent.click(saveButton())
    await waitFor(() =>
      expect(svc.saveManual).toHaveBeenCalledWith({
        month: '2026-11',
        items: [{ employeeCode: 'NV002', workDate: '2026-11-13', workAmount: 1, otHours: null, status: null }]
      })
    )
  })

  it('ô công gõ sai hoặc vượt giới hạn thì chặn lưu, sửa lại đúng thì lưu được', async () => {
    svc.saveManual.mockImplementation(() => ok(tableOf('2026-11')))
    renderPage()
    await userEvent.click(await dayButton('05/11/2026'))
    const popover = await screen.findByRole('dialog')

    await typeInto(within(popover).getByLabelText('Công'), '2')
    expect(within(popover).getByText('Giá trị tối đa là 1')).toBeInTheDocument()
    expect(saveButton()).toBeDisabled()

    // Đóng Popover mà ô vẫn sai: thanh lưu vẫn báo và khóa nút
    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(screen.getByRole('alert')).toHaveTextContent('Giá trị tối đa là 1')
    expect(saveButton()).toBeDisabled()

    await userEvent.click(await dayButton('05/11/2026'))
    await typeInto(within(await screen.findByRole('dialog')).getByLabelText('OT (tối đa 4h)'), 'abc')
    expect(saveButton()).toBeDisabled()
    await typeInto(within(screen.getByRole('dialog')).getByLabelText('OT (tối đa 4h)'), '2')
    await typeInto(within(screen.getByRole('dialog')).getByLabelText('Công'), '0,5')
    expect(saveButton()).toBeEnabled()

    await userEvent.click(saveButton())
    await waitFor(() =>
      expect(svc.saveManual).toHaveBeenCalledWith({
        month: '2026-11',
        items: [{ employeeCode: 'NV001', workDate: '2026-11-05', workAmount: 0.5, otHours: 2, status: null }]
      })
    )
  })

  it('"Hủy thay đổi" bỏ các ô chưa lưu và lỗi nhập', async () => {
    renderPage()
    await userEvent.click(await dayButton('05/11/2026'))
    await typeInto(within(await screen.findByRole('dialog')).getByLabelText('Công'), 'x')
    await userEvent.keyboard('{Escape}')
    expect(saveButton()).toBeDisabled()

    await userEvent.click(screen.getByRole('button', { name: 'Hủy thay đổi' }))
    expect(screen.getByText('Chưa có thay đổi cần lưu')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})

describe('bảng công', () => {
  it('lọc theo tên không dấu, sửa OT trong bảng và gửi đúng payload', async () => {
    svc.saveManual.mockImplementation(() => ok(tableOf('2026-11')))
    renderPage()
    await dayButton('05/11/2026')
    await userEvent.click(screen.getByRole('button', { name: 'Bảng công' }))

    expect(screen.getByText('Nguyễn Văn An')).toBeInTheDocument()
    await userEvent.type(screen.getByPlaceholderText('Tìm theo mã hoặc tên nhân viên'), 'binh')
    expect(screen.getByText('Hiển thị 1/2 nhân viên')).toBeInTheDocument()
    expect(screen.queryByText('Nguyễn Văn An')).not.toBeInTheDocument()

    await typeInto(screen.getByLabelText('OT ngày 03/11 của NV002'), '9')
    expect(screen.getByRole('alert')).toHaveTextContent('Giá trị tối đa là 4')
    expect(saveButton()).toBeDisabled()
    await typeInto(screen.getByLabelText('OT ngày 03/11 của NV002'), '1,5')
    expect(saveButton()).toBeEnabled()

    await userEvent.click(saveButton())
    await waitFor(() =>
      expect(svc.saveManual).toHaveBeenCalledWith({
        month: '2026-11',
        items: [{ employeeCode: 'NV002', workDate: '2026-11-03', workAmount: 1, otHours: 1.5, status: null }]
      })
    )
  })

  it('không có nhân viên khớp thì báo trống', async () => {
    renderPage()
    await dayButton('05/11/2026')
    await userEvent.click(screen.getByRole('button', { name: 'Bảng công' }))
    await userEvent.type(screen.getByPlaceholderText('Tìm theo mã hoặc tên nhân viên'), 'zzz')
    expect(screen.getByText('Không tìm thấy nhân viên phù hợp')).toBeInTheDocument()
  })
})

describe('ngày công chuẩn', () => {
  it('gõ sai hoặc ngoài 1..31 thì khóa nút Lưu; số đúng thì gửi; "Tính lại" gửi null', async () => {
    svc.updateStandardDays.mockImplementation(() => ok(tableOf('2026-11', { standardDays: 22 }), 'Đã cập nhật'))
    renderPage()
    await dayButton('05/11/2026')
    const input = screen.getByLabelText('Ngày công chuẩn')
    expect(input).toHaveValue('25')
    const saveStandard = screen.getByRole('button', { name: 'Lưu ngày công chuẩn' })

    await typeInto(input, '40')
    expect(screen.getByText('Giá trị tối đa là 31')).toBeInTheDocument()
    expect(saveStandard).toBeDisabled()

    await typeInto(input, '22')
    expect(saveStandard).toBeEnabled()
    await userEvent.click(saveStandard)
    await waitFor(() => expect(svc.updateStandardDays).toHaveBeenCalledWith({ month: '2026-11', standardDays: 22 }))

    await userEvent.click(screen.getByRole('button', { name: 'Tính lại' }))
    await waitFor(() =>
      expect(svc.updateStandardDays).toHaveBeenLastCalledWith({ month: '2026-11', standardDays: null })
    )
  })

  it('ô trống thì báo câu cũ và không gửi', async () => {
    renderPage()
    await dayButton('05/11/2026')
    await typeInto(screen.getByLabelText('Ngày công chuẩn'), '')
    await userEvent.click(screen.getByRole('button', { name: 'Lưu ngày công chuẩn' }))
    expect(await screen.findByText('Ngày công chuẩn phải trong khoảng 1..31')).toBeInTheDocument()
    expect(svc.updateStandardDays).not.toHaveBeenCalled()
  })
})

describe('nhập Excel', () => {
  it('chỉ nhận file Excel hoặc CSV, báo lỗi máy chủ khi xem trước, xem trước được thì xác nhận nhập và tải lại', async () => {
    const user = userEvent.setup({ applyAccept: false })
    const preview: AttendanceImportPreview = {
      validRows: [
        { rowNumber: 2, employeeCode: 'NV001', workDate: '2026-11-03', workAmount: 1, otHours: 2, status: null }
      ],
      errorRows: [{ rowNumber: 3, employeeCode: 'NV999', workDate: '2026-11-04', message: 'Không tìm thấy nhân viên' }],
      validCount: 1,
      errorCount: 1
    }
    svc.previewImport.mockImplementationOnce(() => apiError('File không đúng mẫu chấm công'))
    svc.previewImport.mockImplementationOnce(() => ok(preview))
    svc.confirmImport.mockImplementation(() =>
      ok({ importedCount: 1, skippedCount: 0, errors: [] }, 'Đã nhập chấm công')
    )
    renderPage()
    await dayButton('05/11/2026')
    await user.click(screen.getByRole('button', { name: 'Nhập Excel/CSV' }))
    const dialog = await screen.findByRole('dialog', { name: 'Nhập chấm công từ Excel/CSV — tháng 2026-11' })
    const fileInput = dialog.querySelector('input[type=file]') as HTMLInputElement
    // Như bản cũ và backend (AttendanceImportService đọc cả .csv/.txt): nhận Excel và CSV, loại tệp khác
    expect(fileInput).toHaveAttribute('accept', '.xlsx,.xls,.csv,.txt')

    await user.upload(fileInput, new File(['a'], 'cham-cong.pdf', { type: 'application/pdf' }))
    expect(within(dialog).getByRole('alert')).toHaveTextContent('cham-cong.pdf: không đúng định dạng')
    expect(within(dialog).getByRole('button', { name: 'Xem trước' })).toBeDisabled()

    const xlsx = new File(['a'], 'cham-cong.xlsx', {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    })
    await user.upload(fileInput, xlsx)
    await user.click(within(dialog).getByRole('button', { name: 'Xem trước' }))
    expect(await screen.findByText('File không đúng mẫu chấm công')).toBeInTheDocument()
    expect(svc.previewImport).toHaveBeenCalledWith('2026-11', xlsx)
    expect(within(dialog).getByRole('button', { name: 'Xác nhận nhập' })).toBeDisabled()

    await user.click(within(dialog).getByRole('button', { name: 'Xem trước' }))
    expect(await within(dialog).findByText('Hợp lệ 1 dòng, lỗi 1 dòng')).toBeInTheDocument()
    expect(within(dialog).getByText('Không tìm thấy nhân viên')).toBeInTheDocument()
    expect(await screen.findByText('Có 1 dòng lỗi, xem chi tiết bên dưới')).toBeInTheDocument()

    const loads = svc.getTable.mock.calls.length
    await user.click(within(dialog).getByRole('button', { name: 'Xác nhận nhập' }))
    await waitFor(() => expect(svc.confirmImport).toHaveBeenCalledWith({ month: '2026-11', rows: preview.validRows }))
    expect(await within(dialog).findByText('Đã nhập 1 dòng, bỏ qua 0 dòng')).toBeInTheDocument()
    await waitFor(() => expect(svc.getTable.mock.calls.length).toBeGreaterThan(loads))
  })
})

describe('nghỉ hằng tuần', () => {
  it('bỏ hết ngày thì báo câu cũ; chọn thêm thì gửi đúng danh sách', async () => {
    svc.updateWeeklyRest.mockImplementation(() =>
      ok(tableOf('2026-11', { weeklyRestDays: ['SUNDAY', 'SATURDAY'] }), 'Đã cập nhật nghỉ hằng tuần')
    )
    renderPage()
    await dayButton('05/11/2026')
    await userEvent.click(screen.getByRole('button', { name: 'Nghỉ hằng tuần' }))
    const dialog = await screen.findByRole('dialog', { name: 'Cấu hình nghỉ hằng tuần' })
    expect(within(dialog).getByRole('checkbox', { name: 'Chủ nhật' })).toBeChecked()

    await userEvent.click(within(dialog).getByRole('checkbox', { name: 'Chủ nhật' }))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu' }))
    expect(await screen.findByText('Vui lòng chọn ít nhất một ngày nghỉ')).toBeInTheDocument()
    expect(svc.updateWeeklyRest).not.toHaveBeenCalled()

    await userEvent.click(within(dialog).getByRole('checkbox', { name: 'Chủ nhật' }))
    await userEvent.click(within(dialog).getByRole('checkbox', { name: 'Thứ 7' }))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu' }))
    await waitFor(() =>
      expect(svc.updateWeeklyRest).toHaveBeenCalledWith('2026-11', { weeklyRestDays: ['SUNDAY', 'SATURDAY'] })
    )
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(await screen.findByText('Đã cập nhật nghỉ hằng tuần')).toBeInTheDocument()
  })
})

describe('ngày lễ', () => {
  it('giữ luật tên bắt buộc và không trùng ngày; ngày gõ sai chặn lưu; gửi đúng payload', async () => {
    svc.getHolidaySuggestions.mockImplementation(() => ok([{ date: '2026-11-20', name: 'Ngày Nhà giáo Việt Nam' }]))
    svc.updateHolidays.mockImplementation(() => ok(tableOf('2026-11'), 'Đã cập nhật ngày lễ'))
    renderPage()
    await dayButton('05/11/2026')
    expect(screen.getByText('1 gợi ý lễ')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Ngày lễ' }))
    const dialog = await screen.findByRole('dialog', { name: 'Ngày lễ tháng 2026-11' })
    expect(within(dialog).getByText('Tháng này chưa có ngày lễ nào')).toBeInTheDocument()

    await userEvent.click(within(dialog).getByRole('button', { name: '+ Thêm ngày lễ' }))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu' }))
    expect(await screen.findByText('Vui lòng nhập tên cho tất cả ngày lễ')).toBeInTheDocument()

    await userEvent.type(within(dialog).getByLabelText('Tên ngày lễ 1'), 'Ngày thành lập công ty')
    await userEvent.click(await within(dialog).findByRole('button', { name: 'Thêm' }))
    expect(within(dialog).getByText('Đã chọn')).toBeInTheDocument()

    // Đổi ngày dòng 1 trùng ngày gợi ý vừa thêm
    await typeInto(within(dialog).getByLabelText('Ngày lễ 1'), '20/11/2026')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu' }))
    expect(await screen.findByText('Có ngày lễ bị trùng, vui lòng kiểm tra lại')).toBeInTheDocument()

    await typeInto(within(dialog).getByLabelText('Ngày lễ 1'), '31/02/2026')
    expect(within(dialog).getByText('Ngày không hợp lệ, nhập theo dạng DD/MM/YYYY')).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: 'Lưu' })).toBeDisabled()

    await typeInto(within(dialog).getByLabelText('Ngày lễ 1'), '05/12/2026')
    expect(within(dialog).getByText('Ngày nằm ngoài khoảng cho phép')).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: 'Lưu' })).toBeDisabled()

    await typeInto(within(dialog).getByLabelText('Ngày lễ 1'), '19/11/2026')
    expect(within(dialog).getByRole('button', { name: 'Lưu' })).toBeEnabled()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu' }))
    await waitFor(() =>
      expect(svc.updateHolidays).toHaveBeenCalledWith({
        month: '2026-11',
        holidays: [
          { date: '2026-11-19', name: 'Ngày thành lập công ty' },
          { date: '2026-11-20', name: 'Ngày Nhà giáo Việt Nam' }
        ]
      })
    )
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('xóa một dòng ngày lễ thì không gửi dòng đó', async () => {
    svc.getTable.mockImplementation((month: string) =>
      ok(
        tableOf(month, {
          holidays: [
            { date: '2026-11-19', name: 'Ngày thành lập' },
            { date: '2026-11-20', name: 'Ngày Nhà giáo' }
          ]
        })
      )
    )
    svc.updateHolidays.mockImplementation(() => ok(tableOf('2026-11')))
    renderPage()
    await dayButton('05/11/2026')
    expect(screen.getByText('19/11 · Ngày thành lập')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Ngày lễ' }))
    const dialog = await screen.findByRole('dialog', { name: 'Ngày lễ tháng 2026-11' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Xóa ngày lễ 1' }))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu' }))
    await waitFor(() =>
      expect(svc.updateHolidays).toHaveBeenCalledWith({
        month: '2026-11',
        holidays: [{ date: '2026-11-20', name: 'Ngày Nhà giáo' }]
      })
    )
  })
})

describe('tháng đã chốt lương (chỉ xem)', () => {
  it('khóa mọi thao tác ghi: nút cấu hình, nhập Excel, lưu, sửa ô trong Popover', async () => {
    svc.getTable.mockImplementation((month: string) => ok(tableOf(month, { locked: true })))
    renderPage()
    await dayButton('05/11/2026')

    expect(screen.getByText('Tháng này đã chốt lương')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Nghỉ hằng tuần' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Ngày lễ' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Nhập Excel/CSV' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Cấu hình' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Quản lý' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Lưu ngày công chuẩn' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Tính lại' })).toBeDisabled()
    expect(screen.getByLabelText('Ngày công chuẩn')).toBeDisabled()
    expect(saveButton()).toBeDisabled()

    await userEvent.click(await dayButton('05/11/2026'))
    const popover = await screen.findByRole('dialog')
    expect(within(popover).queryByRole('button', { name: 'Nghỉ phép (hưởng lương)' })).not.toBeInTheDocument()
    expect(within(popover).queryByRole('button', { name: '1 công' })).not.toBeInTheDocument()
    expect(within(popover).getByLabelText('Công')).toBeDisabled()
    expect(within(popover).getByLabelText('OT (tối đa 4h)')).toBeDisabled()

    await userEvent.keyboard('{Escape}')
    await userEvent.click(screen.getByRole('button', { name: 'Bảng công' }))
    expect(screen.getByLabelText('Công ngày 03/11 của NV001')).toBeDisabled()
  })
})

describe('ô công gõ sai trong ô nổi của ngày (review Đợt 5 #1)', () => {
  it('gõ sai rồi Esc (không rời ô) thì chặn lưu, không lưu thành 0 công', async () => {
    svc.saveManual.mockImplementation(() => ok(tableOf('2026-11')))
    renderPage()
    await userEvent.click(await dayButton('05/11/2026'))
    const popover = await screen.findByRole('dialog')
    const input = within(popover).getByLabelText('Công')
    await userEvent.clear(input)
    await userEvent.type(input, '2')
    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(saveButton()).toBeDisabled()
    expect(svc.saveManual).not.toHaveBeenCalled()
  })

  it('gõ sai rồi bấm sang ngày khác thì chặn lưu', async () => {
    svc.saveManual.mockImplementation(() => ok(tableOf('2026-11')))
    renderPage()
    await userEvent.click(await dayButton('05/11/2026'))
    const popover = await screen.findByRole('dialog')
    const input = within(popover).getByLabelText('Công')
    await userEvent.clear(input)
    await userEvent.type(input, 'abc')
    await userEvent.click(await dayButton('06/11/2026'))
    await userEvent.keyboard('{Escape}')
    expect(saveButton()).toBeDisabled()
    expect(svc.saveManual).not.toHaveBeenCalled()
  })
})
