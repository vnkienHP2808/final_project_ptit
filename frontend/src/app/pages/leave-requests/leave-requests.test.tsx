import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { Employee } from '@/shared/types/employee.type'
import type { LeaveRequest } from '@/shared/types/leave-request.type'
import LeaveRequestsPage from './index'

const getMy = vi.fn()
const getAdminList = vi.fn()
const getDetail = vi.fn()
const approve = vi.fn()
const reject = vi.fn()
const create = vi.fn()
const createOnBehalf = vi.fn()
const getEmployees = vi.fn()
let roles: string[] = ['SALES_STAFF']

vi.mock('@/shared/hook/useAuthenHook', () => ({
  default: () => ({ user: { userId: 1, username: 'u', roles } })
}))

vi.mock('@/shared/services/leave-request.service', () => ({
  default: {
    getMy: (params: unknown) => getMy(params),
    getAdminList: (params: unknown) => getAdminList(params),
    getDetail: (id: number) => getDetail(id),
    approve: (id: number) => approve(id),
    reject: (id: number, reason: string) => reject(id, reason),
    create: (payload: unknown) => create(payload),
    createOnBehalf: (employeeId: number, payload: unknown) => createOnBehalf(employeeId, payload)
  }
}))

vi.mock('@/shared/services/employee.service', () => ({
  default: { getList: (params: unknown) => getEmployees(params) }
}))

const employee = (id: number, code: string, fullName: string) => ({
  id,
  code,
  fullName,
  department: 'Kho',
  position: 'Thủ kho',
  email: `${code.toLowerCase()}@shop.vn`,
  phone: '0900000000'
})

const pending: LeaveRequest = {
  id: 11,
  leaveType: 'SICK',
  startDate: '2026-11-03',
  endDate: '2026-11-05',
  reason: 'Bị sốt cao',
  status: 'PENDING',
  rejectReason: null,
  createdAt: '2026-11-01T08:30:00',
  requestedBy: 'nguyenvana',
  employee: employee(1, 'NV001', 'Nguyễn Văn An')
}

const approved: LeaveRequest = {
  ...pending,
  id: 12,
  leaveType: 'ANNUAL',
  startDate: '2026-10-20',
  endDate: '2026-10-20',
  reason: 'Việc gia đình',
  status: 'APPROVED',
  employee: employee(2, 'NV002', 'Trần Thị Bình')
}

const rejected: LeaveRequest = {
  ...pending,
  id: 13,
  leaveType: 'UNPAID',
  reason: 'Đi du lịch',
  status: 'REJECTED',
  rejectReason: 'Cao điểm bán hàng',
  employee: employee(3, 'NV003', 'Lê Văn Cường')
}

const page = <T,>(content: T[]) =>
  Promise.resolve({ data: { data: { content, totalElements: content.length }, message: 'OK' } })
const ok = <T,>(data: T) => Promise.resolve({ data: { data, message: 'OK' } })

const staff: Employee[] = [
  { ...employee(5, 'NV005', 'Phạm Thu Hà'), id: 5 } as unknown as Employee,
  { ...employee(6, 'NV006', 'Đỗ Minh Khoa'), id: 6 } as unknown as Employee
]

const renderPage = () =>
  render(
    <ToastProvider>
      <ConfirmProvider>
        <LeaveRequestsPage />
      </ConfirmProvider>
    </ToastProvider>
  )

const rowOf = async (text: string) => (await screen.findByText(text)).closest('tr') as HTMLElement

const openCreate = async () => {
  await userEvent.click(screen.getByRole('button', { name: 'Tạo đơn nghỉ' }))
  return screen.getByRole('dialog', { name: 'Tạo đơn nghỉ phép' })
}

const fillForm = async (
  dialog: HTMLElement,
  values: { type?: string; from?: string; to?: string; reason?: string }
) => {
  if (values.type) await userEvent.selectOptions(within(dialog).getByLabelText(/^Loại nghỉ/), values.type)
  if (values.from) await userEvent.type(within(dialog).getByLabelText(/^Từ ngày/), values.from)
  if (values.to) await userEvent.type(within(dialog).getByLabelText(/^Đến ngày/), values.to)
  if (values.reason) await userEvent.type(within(dialog).getByLabelText(/^Lý do/), values.reason)
}

beforeEach(() => {
  vi.clearAllMocks()
  roles = ['SALES_STAFF']
  getMy.mockImplementation(() => page([pending, approved]))
  getAdminList.mockImplementation(() => page([pending, approved, rejected]))
  getDetail.mockImplementation((id: number) => ok([pending, approved, rejected].find((r) => r.id === id)))
  getEmployees.mockImplementation(() => page(staff))
  approve.mockImplementation(() => ok(null))
  reject.mockImplementation(() => ok(null))
  create.mockImplementation(() => ok(null))
  createOnBehalf.mockImplementation(() => ok(null))
})

describe('list', () => {
  it('shows only my requests for a normal employee, without tabs', async () => {
    renderPage()
    expect(screen.getByRole('heading', { name: 'Nghỉ phép' })).toBeInTheDocument()
    const row = await rowOf('Nguyễn Văn An')
    expect(within(row).getByText('NV001')).toBeInTheDocument()
    expect(within(row).getByText('Ốm đau')).toBeInTheDocument()
    expect(within(row).getByText('03/11/2026 → 05/11/2026')).toBeInTheDocument()
    expect(within(row).getByText('3 ngày')).toBeInTheDocument()
    expect(within(row).getByText('Chờ duyệt').closest('.sb-badge')).not.toBeNull()
    expect(
      within(await rowOf('Trần Thị Bình'))
        .getByText('Đã duyệt')
        .closest('.sb-badge')
    ).not.toBeNull()
    expect(screen.queryByRole('tab')).not.toBeInTheDocument()
    expect(getAdminList).not.toHaveBeenCalled()
    expect(getMy).toHaveBeenCalledWith({ page: 0, size: 10, status: undefined })
    expect(screen.getByText('1–2 trong 2 đơn')).toBeInTheDocument()
  })

  it('opens the manage tab first for HR and switches to my requests', async () => {
    roles = ['HR_STAFF']
    renderPage()
    expect(
      within(await rowOf('Lê Văn Cường'))
        .getByText('Từ chối')
        .closest('.sb-badge')
    ).not.toBeNull()
    expect(screen.getByRole('tab', { name: /Quản lý đơn/ })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByText('1–3 trong 3 đơn')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('tab', { name: 'Đơn của tôi' }))
    expect(screen.queryByText('Lê Văn Cường')).not.toBeInTheDocument()
    expect(screen.getByText('1–2 trong 2 đơn')).toBeInTheDocument()
  })

  it('filters by status from the first page', async () => {
    renderPage()
    await rowOf('Nguyễn Văn An')
    await userEvent.selectOptions(screen.getByLabelText('Lọc trạng thái'), 'APPROVED')
    await waitFor(() => expect(getMy).toHaveBeenLastCalledWith({ page: 0, size: 10, status: 'APPROVED' }))
  })

  it('maps the 1-based pager to the 0-based API page', async () => {
    getMy.mockImplementation(() =>
      Promise.resolve({ data: { data: { content: [pending], totalElements: 25 }, message: 'OK' } })
    )
    renderPage()
    expect(await screen.findByText('1–10 trong 25 đơn')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '2' }))
    await waitFor(() => expect(getMy).toHaveBeenLastCalledWith({ page: 1, size: 10, status: undefined }))
  })

  it('shows an empty state', async () => {
    getMy.mockImplementation(() => page([]))
    renderPage()
    expect(await screen.findByText('Chưa có đơn nghỉ phép')).toBeInTheDocument()
  })
})

describe('create form', () => {
  it('keeps every required message and does not submit', async () => {
    renderPage()
    const dialog = await openCreate()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Gửi đơn' }))
    const error = { selector: '[role=alert]' }
    expect(await within(dialog).findByText('Chọn loại nghỉ', error)).toBeInTheDocument()
    expect(within(dialog).getByText('Chọn ngày bắt đầu', error)).toBeInTheDocument()
    expect(within(dialog).getByText('Chọn ngày kết thúc', error)).toBeInTheDocument()
    expect(within(dialog).getByText('Nhập lý do nghỉ', error)).toBeInTheDocument()
    expect(create).not.toHaveBeenCalled()
  })

  it('rejects an end date before the start date with the old message', async () => {
    renderPage()
    const dialog = await openCreate()
    await fillForm(dialog, { type: 'SICK', from: '05/11/2026', to: '04/11/2026', reason: 'Bị sốt' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Gửi đơn' }))
    expect(await within(dialog).findByText('Ngày kết thúc phải sau ngày bắt đầu')).toBeInTheDocument()
    expect(create).not.toHaveBeenCalled()
  })

  it('blocks submit while a typed date is invalid', async () => {
    renderPage()
    const dialog = await openCreate()
    await fillForm(dialog, { type: 'SICK', from: '31/13/2026', to: '04/11/2026', reason: 'Bị sốt' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Gửi đơn' }))
    expect(await within(dialog).findByText('Ngày không hợp lệ, nhập theo dạng DD/MM/YYYY')).toBeInTheDocument()
    expect(create).not.toHaveBeenCalled()
  })

  it('sends YYYY-MM-DD dates for my own request; same start and end day is allowed', async () => {
    renderPage()
    await rowOf('Nguyễn Văn An')
    const dialog = await openCreate()
    expect(within(dialog).queryByLabelText('Đăng ký cho')).not.toBeInTheDocument()
    expect(getEmployees).not.toHaveBeenCalled()
    await fillForm(dialog, { type: 'SICK', from: '04/11/2026', to: '04/11/2026', reason: 'Bị sốt' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Gửi đơn' }))
    await waitFor(() =>
      expect(create).toHaveBeenCalledWith({
        leaveType: 'SICK',
        startDate: '2026-11-04',
        endDate: '2026-11-04',
        reason: 'Bị sốt'
      })
    )
    expect(await screen.findByText('Tạo đơn nghỉ phép thành công')).toBeInTheDocument()
    expect(screen.queryByRole('dialog', { name: 'Tạo đơn nghỉ phép' })).not.toBeInTheDocument()
    expect(getMy).toHaveBeenCalledTimes(2)
  })

  it('lets HR register on behalf of an employee', async () => {
    roles = ['OWNER']
    renderPage()
    await rowOf('Lê Văn Cường')
    const dialog = await openCreate()
    await waitFor(() => expect(getEmployees).toHaveBeenCalledWith({ page: 0, size: 50, search: undefined }))
    await userEvent.click(within(dialog).getByLabelText('Đăng ký cho'))
    await userEvent.click(await screen.findByRole('option', { name: 'NV005 · Phạm Thu Hà' }))
    await fillForm(dialog, { type: 'ANNUAL', from: '10/11/2026', to: '12/11/2026', reason: 'Về quê' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Gửi đơn' }))
    await waitFor(() =>
      expect(createOnBehalf).toHaveBeenCalledWith(5, {
        leaveType: 'ANNUAL',
        startDate: '2026-11-10',
        endDate: '2026-11-12',
        reason: 'Về quê'
      })
    )
    expect(create).not.toHaveBeenCalled()
    expect(await screen.findByText('Đăng ký nghỉ hộ nhân viên thành công')).toBeInTheDocument()
  })

  it('keeps the dialog open and shows the backend error', async () => {
    create.mockImplementation(() => Promise.reject(new Error('boom')))
    renderPage()
    const dialog = await openCreate()
    await fillForm(dialog, { type: 'SICK', from: '04/11/2026', to: '05/11/2026', reason: 'Bị sốt' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Gửi đơn' }))
    expect(await screen.findByText('Có lỗi xảy ra. Vui lòng thử lại.')).toBeInTheDocument()
    expect(screen.getByRole('dialog', { name: 'Tạo đơn nghỉ phép' })).toBeInTheDocument()
  })
})

describe('detail, approve and reject', () => {
  it('approves only after confirming', async () => {
    roles = ['HR_STAFF']
    renderPage()
    await userEvent.click(await rowOf('Nguyễn Văn An'))
    const detail = screen.getByRole('dialog', { name: 'Chi tiết đơn nghỉ phép' })
    await waitFor(() => expect(getDetail).toHaveBeenCalledWith(11))
    expect(within(detail).getByText('Bị sốt cao')).toBeInTheDocument()

    await userEvent.click(within(detail).getByRole('button', { name: 'Duyệt đơn' }))
    const confirm = screen.getByRole('dialog', { name: 'Duyệt đơn nghỉ phép?' })
    await userEvent.click(within(confirm).getByRole('button', { name: 'Hủy' }))
    expect(approve).not.toHaveBeenCalled()

    await userEvent.click(within(detail).getByRole('button', { name: 'Duyệt đơn' }))
    await userEvent.click(
      within(screen.getByRole('dialog', { name: 'Duyệt đơn nghỉ phép?' })).getByRole('button', { name: 'Duyệt đơn' })
    )
    await waitFor(() => expect(approve).toHaveBeenCalledWith(11))
    expect(await screen.findByText('Duyệt đơn thành công')).toBeInTheDocument()
    expect(screen.queryByRole('dialog', { name: 'Chi tiết đơn nghỉ phép' })).not.toBeInTheDocument()
  })

  it('requires a reject reason and sends it trimmed', async () => {
    roles = ['HR_STAFF']
    renderPage()
    const row = await rowOf('Nguyễn Văn An')
    await userEvent.click(within(row).getByRole('button', { name: 'Chi tiết' }))
    expect(getDetail).toHaveBeenCalledTimes(1)
    const detail = screen.getByRole('dialog', { name: 'Chi tiết đơn nghỉ phép' })
    await userEvent.click(await within(detail).findByRole('button', { name: 'Từ chối' }))

    const dialog = screen.getByRole('dialog', { name: 'Từ chối đơn của Nguyễn Văn An' })
    expect(screen.queryByRole('dialog', { name: 'Chi tiết đơn nghỉ phép' })).not.toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Từ chối' }))
    expect(await screen.findByText('Nhập lý do từ chối')).toBeInTheDocument()
    expect(reject).not.toHaveBeenCalled()

    await userEvent.type(within(dialog).getByPlaceholderText('Nhập lý do từ chối (bắt buộc)'), '  Thiếu người  ')
    expect(within(dialog).getByText('15/500')).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Từ chối' }))
    await waitFor(() => expect(reject).toHaveBeenCalledWith(11, 'Thiếu người'))
    expect(await screen.findByText('Từ chối đơn thành công')).toBeInTheDocument()
  })

  it('hides decisions from a normal employee and does not call the detail API', async () => {
    renderPage()
    await userEvent.click(await rowOf('Nguyễn Văn An'))
    const detail = screen.getByRole('dialog', { name: 'Chi tiết đơn nghỉ phép' })
    expect(within(detail).getByText('Đơn đang chờ nhân sự duyệt')).toBeInTheDocument()
    expect(within(detail).queryByRole('button', { name: 'Duyệt đơn' })).not.toBeInTheDocument()
    expect(within(detail).queryByRole('button', { name: 'Từ chối' })).not.toBeInTheDocument()
    expect(getDetail).not.toHaveBeenCalled()
  })

  it('shows the reject reason and no decision buttons for a rejected request', async () => {
    roles = ['HR_STAFF']
    renderPage()
    await userEvent.click(await rowOf('Lê Văn Cường'))
    const detail = screen.getByRole('dialog', { name: 'Chi tiết đơn nghỉ phép' })
    expect(await within(detail).findByText('Đơn đã bị từ chối')).toBeInTheDocument()
    expect(within(detail).getByText('Cao điểm bán hàng')).toBeInTheDocument()
    expect(within(detail).queryByRole('button', { name: 'Duyệt đơn' })).not.toBeInTheDocument()
  })
})
