// Test trang Tài khoản: mock service và người đăng nhập, bọc ToastProvider + ConfirmProvider giống Root.tsx
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { AdminUser, AdminUserListParams, EmployeeLinkOption } from '@/shared/types/admin-user.type'
import type { RoleCode } from '@/shared/types/auth.type'
import AdminUsersPage from './index'

const svc = vi.hoisted(() => ({
  getList: vi.fn(),
  getLinkableEmployees: vi.fn(),
  create: vi.fn(),
  update: vi.fn(),
  lock: vi.fn(),
  unlock: vi.fn(),
  deactivate: vi.fn()
}))
const auth = vi.hoisted(() => ({ userId: 1, roles: ['OWNER'] as RoleCode[] }))

vi.mock('@/shared/services/admin-user.service', () => ({ default: svc }))
vi.mock('@/shared/hook/useAuthenHook', () => ({
  default: () => ({ user: { userId: auth.userId, roles: auth.roles } })
}))

const USERS: AdminUser[] = [
  {
    id: 1,
    fullName: 'Lê Chủ Shop',
    username: 'owner',
    email: 'owner@congty.vn',
    phone: '0900000001',
    status: 'ACTIVE',
    roles: ['OWNER'],
    createdAt: '2026-01-15T08:00:00'
  },
  {
    id: 2,
    fullName: 'Trần Thị Bình',
    username: 'binh',
    email: 'binh@congty.vn',
    phone: null,
    status: 'ACTIVE',
    roles: ['SALES_STAFF', 'ACCOUNTANT'],
    createdAt: '2026-03-02T08:00:00'
  },
  {
    id: 3,
    fullName: 'Phan Quản Trị',
    username: 'admin',
    email: 'admin@congty.vn',
    phone: null,
    status: 'LOCKED',
    roles: ['ADMIN'],
    createdAt: '2026-02-01T08:00:00'
  },
  {
    id: 4,
    fullName: 'Đỗ Văn Nghỉ',
    username: 'nghi',
    email: 'nghi@congty.vn',
    phone: null,
    status: 'INACTIVE',
    roles: ['WAREHOUSE_STAFF'],
    createdAt: '2026-02-10T08:00:00'
  }
]

const EMPLOYEES: EmployeeLinkOption[] = [
  { id: 5, code: 'NV001', fullName: 'Phạm Văn Dũng', email: 'dung@congty.vn', userId: null },
  { id: 6, code: 'NV002', fullName: 'Trần Thị Bình', email: 'binh@congty.vn', userId: 2 }
]

const STAT_TOTALS: Record<string, number> = { ALL: 30, ACTIVE: 21, LOCKED: 4, INACTIVE: 5 }

const ok = <T,>(data: T, message = 'OK') => Promise.resolve({ data: { code: 200, message, data } })
const page = (content: AdminUser[], totalElements: number) => ok({ content, totalElements, totalPages: 1 })
const apiError = (message: string) =>
  Promise.reject(
    Object.assign(new Error(message), { isAxiosError: true, response: { status: 400, data: { message } } })
  )

// Thống kê gọi getList với size=1; còn lại là danh sách của bảng
const listCalls = () =>
  svc.getList.mock.calls.map(([params]) => params as AdminUserListParams).filter((params) => params.size !== 1)
const lastListCall = () => listCalls()[listCalls().length - 1]

const renderPage = () =>
  render(
    <ToastProvider>
      <ConfirmProvider>
        <AdminUsersPage />
      </ConfirmProvider>
    </ToastProvider>
  )

const rowOf = async (text: string) => (await screen.findByText(text)).closest('tr') as HTMLElement

beforeEach(() => {
  vi.clearAllMocks()
  auth.userId = 1
  auth.roles = ['OWNER']
  svc.getList.mockImplementation((params: AdminUserListParams) =>
    params.size === 1 ? page([], STAT_TOTALS[params.status ?? 'ALL']) : page(USERS, 25)
  )
  svc.getLinkableEmployees.mockImplementation(() => ok(EMPLOYEES))
})

describe('bảng tài khoản', () => {
  it('hiện đủ thông tin từng tài khoản và gọi API trang 0', async () => {
    renderPage()
    const self = await rowOf('Lê Chủ Shop')
    expect(within(self).getByText('Bạn')).toBeInTheDocument()
    expect(within(self).getByText('@owner')).toBeInTheDocument()
    expect(within(self).getByText('owner@congty.vn')).toBeInTheDocument()
    expect(within(self).getByText('0900000001')).toBeInTheDocument()
    expect(within(self).getByText('Chủ doanh nghiệp')).toBeInTheDocument()
    expect(within(self).getByText('Đang hoạt động')).toBeInTheDocument()
    expect(within(self).getByText('15/01/2026')).toBeInTheDocument()

    const binh = await rowOf('Trần Thị Bình')
    expect(within(binh).getByText('Chưa cập nhật')).toBeInTheDocument()
    expect(within(binh).getByText('Nhân viên bán hàng')).toBeInTheDocument()
    expect(within(binh).getByText('Kế toán')).toBeInTheDocument()
    expect(within(binh).queryByText('Bạn')).not.toBeInTheDocument()

    expect(within(await rowOf('Phan Quản Trị')).getByText('Đã khóa')).toBeInTheDocument()
    expect(within(await rowOf('Đỗ Văn Nghỉ')).getByText('Đã vô hiệu hoá')).toBeInTheDocument()

    expect(lastListCall()).toEqual({
      page: 0,
      size: 10,
      search: undefined,
      status: undefined,
      role: undefined,
      includeInactive: false
    })
  })

  it('thẻ thống kê hiện số toàn hệ thống và bấm thẻ thì lọc theo trạng thái', async () => {
    renderPage()
    await rowOf('Lê Chủ Shop')
    const total = screen.getByRole('button', { name: /Tổng tài khoản/ })
    await waitFor(() => expect(total).toHaveTextContent('30'))
    expect(screen.getByRole('button', { name: /^Đang hoạt động/ })).toHaveTextContent('21')
    expect(screen.getByRole('button', { name: /^Đã khóa/ })).toHaveTextContent('4')
    const inactive = screen.getByRole('button', { name: /^Đã vô hiệu hoá/ })
    expect(inactive).toHaveTextContent('5')

    await userEvent.click(inactive)
    await waitFor(() => expect(lastListCall()).toMatchObject({ page: 0, status: 'INACTIVE', includeInactive: true }))
    expect(inactive).toHaveAttribute('aria-pressed', 'true')

    await userEvent.click(total)
    await waitFor(() => expect(lastListCall()).toMatchObject({ status: undefined, includeInactive: true }))
    expect(total).toHaveAttribute('aria-pressed', 'true')
  })

  it('phân trang: Pagination đếm từ 1, API nhận trang đếm từ 0', async () => {
    renderPage()
    await rowOf('Lê Chủ Shop')
    expect(screen.getByText('1–10 trong 25 tài khoản')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '2' }))
    await waitFor(() => expect(lastListCall()).toMatchObject({ page: 1, size: 10 }))
    expect(screen.getByRole('button', { name: '2' })).toHaveAttribute('aria-current', 'page')
    await userEvent.selectOptions(screen.getByLabelText('Số dòng mỗi trang'), '20')
    await waitFor(() => expect(lastListCall()).toMatchObject({ page: 0, size: 20 }))
  })

  it('lọc theo trạng thái, vai trò, từ khóa rồi xóa lọc', async () => {
    renderPage()
    await rowOf('Lê Chủ Shop')
    await userEvent.selectOptions(screen.getByLabelText('Trạng thái'), 'LOCKED')
    await waitFor(() => expect(lastListCall()).toMatchObject({ status: 'LOCKED', includeInactive: false }))
    await userEvent.selectOptions(screen.getByLabelText('Vai trò'), 'ACCOUNTANT')
    await waitFor(() => expect(lastListCall()).toMatchObject({ status: 'LOCKED', role: 'ACCOUNTANT' }))
    await userEvent.type(screen.getByLabelText('Tìm kiếm'), 'binh')
    await waitFor(() => expect(lastListCall()).toMatchObject({ search: 'binh', page: 0 }))

    await userEvent.click(screen.getByRole('button', { name: 'Xóa lọc' }))
    await waitFor(() =>
      expect(lastListCall()).toEqual({
        page: 0,
        size: 10,
        search: undefined,
        status: undefined,
        role: undefined,
        includeInactive: false
      })
    )
    expect(screen.getByLabelText('Tìm kiếm')).toHaveValue('')
  })

  it('lỗi tải danh sách hiện thông báo và nút Thử lại', async () => {
    svc.getList.mockImplementation((params: AdminUserListParams) =>
      params.size === 1 ? page([], 0) : apiError('Mất kết nối máy chủ')
    )
    renderPage()
    expect(await screen.findByText('Không tải được danh sách tài khoản')).toBeInTheDocument()
    expect(screen.getByText('Mất kết nối máy chủ')).toBeInTheDocument()
    svc.getList.mockImplementation((params: AdminUserListParams) => (params.size === 1 ? page([], 0) : page(USERS, 4)))
    await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
    expect(await rowOf('Lê Chủ Shop')).toBeInTheDocument()
  })

  it('bảng trống: chưa lọc thì mời thêm tài khoản đầu tiên, đang lọc thì nút xóa bộ lọc', async () => {
    svc.getList.mockImplementation((params: AdminUserListParams) => (params.size === 1 ? page([], 0) : page([], 0)))
    renderPage()
    expect(await screen.findByText('Chưa có tài khoản nào trong hệ thống')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Thêm tài khoản đầu tiên' }))
    expect(await screen.findByRole('dialog', { name: 'Thêm tài khoản mới' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Hủy' }))

    await userEvent.selectOptions(screen.getByLabelText('Vai trò'), 'ADMIN')
    expect(await screen.findByText('Không tìm thấy tài khoản phù hợp')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Xóa bộ lọc' }))
    await waitFor(() => expect(lastListCall()).toMatchObject({ role: undefined }))
  })
})

describe('quyền thao tác', () => {
  it('HR_STAFF không thao tác được tài khoản quản trị, kèm câu giải thích', async () => {
    auth.userId = 99
    auth.roles = ['HR_STAFF']
    renderPage()
    const admin = await rowOf('Phan Quản Trị')
    expect(within(admin).getByRole('button', { name: 'Chỉnh sửa tài khoản Phan Quản Trị' })).toBeDisabled()
    expect(within(admin).getByRole('button', { name: 'Mở khóa tài khoản Phan Quản Trị' })).toBeDisabled()
    expect(within(admin).getByRole('button', { name: 'Vô hiệu hoá tài khoản Phan Quản Trị' })).toBeDisabled()
    for (const button of within(admin).getAllByRole('button')) {
      await userEvent.hover(button.parentElement!)
      expect(await screen.findByRole('tooltip')).toHaveTextContent('Chỉ ADMIN/OWNER được thao tác tài khoản quản trị')
      await userEvent.unhover(button.parentElement!)
    }

    const owner = await rowOf('Lê Chủ Shop')
    expect(within(owner).getByRole('button', { name: 'Chỉnh sửa tài khoản Lê Chủ Shop' })).toBeDisabled()

    const binh = await rowOf('Trần Thị Bình')
    expect(within(binh).getByRole('button', { name: 'Chỉnh sửa tài khoản Trần Thị Bình' })).toBeEnabled()
    expect(within(binh).getByRole('button', { name: 'Khóa tài khoản Trần Thị Bình' })).toBeEnabled()
  })

  it('HR_STAFF chỉ được gán vai trò nghiệp vụ', async () => {
    auth.userId = 99
    auth.roles = ['HR_STAFF']
    renderPage()
    await rowOf('Lê Chủ Shop')
    await userEvent.click(screen.getByRole('button', { name: 'Thêm tài khoản' }))
    const dialog = await screen.findByRole('dialog', { name: 'Thêm tài khoản mới' })
    expect(
      within(dialog).getByText('Vai trò Nhân sự chỉ được gán các vai trò nghiệp vụ, không gán quyền quản trị.')
    ).toBeInTheDocument()
    const roles = within(dialog).getByRole('group', { name: 'Vai trò' })
    expect(within(roles).getAllByRole('checkbox')).toHaveLength(5)
    expect(within(roles).getByRole('checkbox', { name: /Người duyệt thuế/ })).toBeInTheDocument()
    expect(within(roles).queryByRole('checkbox', { name: /Quản trị viên/ })).not.toBeInTheDocument()
    expect(within(roles).queryByRole('checkbox', { name: /Chủ doanh nghiệp/ })).not.toBeInTheDocument()
  })

  it('không tự khóa hay vô hiệu hoá tài khoản đang đăng nhập', async () => {
    renderPage()
    const self = await rowOf('Lê Chủ Shop')
    expect(within(self).getByRole('button', { name: 'Khóa tài khoản Lê Chủ Shop' })).toBeDisabled()
    const lock = within(self).getByRole('button', { name: 'Khóa tài khoản Lê Chủ Shop' })
    await userEvent.hover(lock.parentElement!)
    expect(await screen.findByRole('tooltip')).toHaveTextContent('Bạn không thể tự khóa tài khoản đang đăng nhập')
    await userEvent.unhover(lock.parentElement!)
    expect(within(self).getByRole('button', { name: 'Vô hiệu hoá tài khoản Lê Chủ Shop' })).toBeDisabled()
    const deactivate = within(self).getByRole('button', { name: 'Vô hiệu hoá tài khoản Lê Chủ Shop' })
    await userEvent.hover(deactivate.parentElement!)
    expect(await screen.findByRole('tooltip')).toHaveTextContent(
      'Bạn không thể tự vô hiệu hoá tài khoản đang đăng nhập'
    )
    expect(within(self).getByRole('button', { name: 'Chỉnh sửa tài khoản Lê Chủ Shop' })).toBeEnabled()
  })
})

describe('form tạo tài khoản', () => {
  it('giữ luật kiểm tra cũ, gửi đúng mảng vai trò đã chọn', async () => {
    svc.create.mockImplementation(() => ok(USERS[1], 'Tạo tài khoản thành công'))
    renderPage()
    await rowOf('Lê Chủ Shop')
    await userEvent.click(screen.getByRole('button', { name: 'Thêm tài khoản' }))
    const dialog = await screen.findByRole('dialog', { name: 'Thêm tài khoản mới' })
    // Mật khẩu ban đầu được sinh sẵn 12 ký tự
    expect((within(dialog).getByLabelText(/^Mật khẩu ban đầu/) as HTMLInputElement).value).toHaveLength(12)

    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo tài khoản' }))
    expect(await within(dialog).findByText('Vui lòng nhập họ và tên')).toBeInTheDocument()
    expect(within(dialog).getByText('Vui lòng nhập tên đăng nhập')).toBeInTheDocument()
    expect(within(dialog).getByText('Vui lòng nhập email')).toBeInTheDocument()
    expect(within(dialog).getByText('Vui lòng chọn ít nhất một vai trò')).toBeInTheDocument()

    await userEvent.type(within(dialog).getByLabelText(/^Tên đăng nhập/), 'tên có dấu')
    await userEvent.type(within(dialog).getByLabelText(/^Email/), 'sai-dinh-dang')
    await userEvent.type(within(dialog).getByLabelText(/^Số điện thoại/), '12345')
    const password = within(dialog).getByLabelText(/^Mật khẩu ban đầu/)
    await userEvent.clear(password)
    await userEvent.type(password, 'abc')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo tài khoản' }))
    expect(
      await within(dialog).findByText('Tên đăng nhập chỉ gồm chữ không dấu, số, dấu chấm, gạch dưới hoặc gạch ngang')
    ).toBeInTheDocument()
    expect(within(dialog).getByText('Email không đúng định dạng')).toBeInTheDocument()
    expect(within(dialog).getByText('Số điện thoại phải bắt đầu bằng 0 và có đúng 10 chữ số')).toBeInTheDocument()
    expect(within(dialog).getByText('Mật khẩu phải có ít nhất 6 ký tự')).toBeInTheDocument()
    expect(svc.create).not.toHaveBeenCalled()

    await userEvent.type(within(dialog).getByLabelText(/^Họ và tên/), '  Lê Văn Cường ')
    const username = within(dialog).getByLabelText(/^Tên đăng nhập/)
    await userEvent.clear(username)
    await userEvent.type(username, 'cuong.le')
    const email = within(dialog).getByLabelText(/^Email/)
    await userEvent.clear(email)
    await userEvent.type(email, 'cuong@congty.vn')
    await userEvent.clear(within(dialog).getByLabelText(/^Số điện thoại/))
    await userEvent.clear(password)
    await userEvent.type(password, 'Matkhau@123')

    const roles = within(dialog).getByRole('group', { name: 'Vai trò' })
    await userEvent.click(within(roles).getByRole('checkbox', { name: /^Nhân viên bán hàng/ }))
    await userEvent.click(within(roles).getByRole('checkbox', { name: /^Nhân viên kho/ }))
    await userEvent.click(within(roles).getByRole('checkbox', { name: /^Kế toán/ }))
    await userEvent.click(within(roles).getByRole('checkbox', { name: /^Nhân viên bán hàng/ }))
    expect(within(roles).getByRole('checkbox', { name: /^Nhân viên bán hàng/ })).not.toBeChecked()
    expect(within(roles).getByRole('checkbox', { name: /^Kế toán/ })).toBeChecked()

    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo tài khoản' }))
    await waitFor(() =>
      expect(svc.create).toHaveBeenCalledWith({
        fullname: 'Lê Văn Cường',
        username: 'cuong.le',
        password: 'Matkhau@123',
        email: 'cuong@congty.vn',
        phone: null,
        roles: ['ACCOUNTANT', 'WAREHOUSE_STAFF'],
        employeeId: null
      })
    )
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Thêm tài khoản mới' })).not.toBeInTheDocument())
    expect(await screen.findByText('Tạo tài khoản thành công')).toBeInTheDocument()
  })

  it('chọn hồ sơ nhân viên thì tự điền họ tên, email, tên đăng nhập và gửi employeeId', async () => {
    svc.create.mockImplementation(() => ok(USERS[1], 'Tạo tài khoản thành công'))
    renderPage()
    await rowOf('Lê Chủ Shop')
    await userEvent.click(screen.getByRole('button', { name: 'Thêm tài khoản' }))
    const dialog = await screen.findByRole('dialog', { name: 'Thêm tài khoản mới' })
    await waitFor(() => expect(svc.getLinkableEmployees).toHaveBeenCalled())

    await userEvent.click(within(dialog).getByRole('combobox', { name: 'Hồ sơ nhân viên' }))
    // Hồ sơ đã có tài khoản (NV002) bị ẩn khi tạo mới
    expect(screen.queryByRole('option', { name: /NV002/ })).not.toBeInTheDocument()
    await userEvent.click(await screen.findByRole('option', { name: 'NV001 · Phạm Văn Dũng · dung@congty.vn' }))

    expect(within(dialog).getByLabelText(/^Họ và tên/)).toHaveValue('Phạm Văn Dũng')
    expect(within(dialog).getByLabelText(/^Email/)).toHaveValue('dung@congty.vn')
    expect(within(dialog).getByLabelText(/^Tên đăng nhập/)).toHaveValue('nv001')

    await userEvent.click(within(dialog).getByRole('checkbox', { name: /^Nhân sự/ }))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo tài khoản' }))
    await waitFor(() =>
      expect(svc.create).toHaveBeenCalledWith(
        expect.objectContaining({
          fullname: 'Phạm Văn Dũng',
          username: 'nv001',
          email: 'dung@congty.vn',
          roles: ['HR_STAFF'],
          employeeId: 5
        })
      )
    )
  })

  it('nút Tạo mật khẩu sinh mật khẩu mới và báo thành công', async () => {
    renderPage()
    await rowOf('Lê Chủ Shop')
    await userEvent.click(screen.getByRole('button', { name: 'Thêm tài khoản' }))
    const dialog = await screen.findByRole('dialog', { name: 'Thêm tài khoản mới' })
    const password = within(dialog).getByLabelText(/^Mật khẩu ban đầu/) as HTMLInputElement
    const before = password.value
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo mật khẩu' }))
    expect(password.value).toHaveLength(12)
    expect(password.value).not.toBe(before)
    expect(await screen.findByText('Đã tạo mật khẩu ngẫu nhiên')).toBeInTheDocument()
  })

  it('tạo lỗi thì giữ form mở và báo lỗi', async () => {
    svc.create.mockImplementation(() => apiError('Tên đăng nhập đã tồn tại'))
    renderPage()
    await rowOf('Lê Chủ Shop')
    await userEvent.click(screen.getByRole('button', { name: 'Thêm tài khoản' }))
    const dialog = await screen.findByRole('dialog', { name: 'Thêm tài khoản mới' })
    await userEvent.type(within(dialog).getByLabelText(/^Họ và tên/), 'Lê Văn Cường')
    await userEvent.type(within(dialog).getByLabelText(/^Tên đăng nhập/), 'cuong')
    await userEvent.type(within(dialog).getByLabelText(/^Email/), 'cuong@congty.vn')
    await userEvent.click(within(dialog).getByRole('checkbox', { name: /^Kế toán/ }))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo tài khoản' }))
    expect(await screen.findByText('Tên đăng nhập đã tồn tại')).toBeInTheDocument()
    expect(screen.getByRole('dialog', { name: 'Thêm tài khoản mới' })).toBeInTheDocument()
  })
})

describe('form sửa tài khoản', () => {
  it('bỏ chọn hồ sơ đã liên kết và gửi yêu cầu gỡ liên kết rõ ràng', async () => {
    svc.update.mockImplementation(() => ok(USERS[1], 'Cập nhật tài khoản thành công'))
    renderPage()
    const row = await rowOf('Trần Thị Bình')
    await userEvent.click(within(row).getByRole('button', { name: 'Chỉnh sửa tài khoản Trần Thị Bình' }))
    const dialog = await screen.findByRole('dialog', { name: 'Cập nhật tài khoản' })
    const employee = within(dialog).getByRole('combobox', { name: 'Hồ sơ nhân viên' })
    await waitFor(() => expect(employee).toHaveValue('NV002 · Trần Thị Bình · binh@congty.vn'))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Bỏ chọn' }))
    expect(employee).toHaveValue('')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() =>
      expect(svc.update).toHaveBeenCalledWith(2, expect.objectContaining({ employeeId: null, unlinkEmployee: true }))
    )
  })

  it('điền sẵn dữ liệu, báo khi đổi vai trò và gửi update', async () => {
    svc.update.mockImplementation(() => ok(USERS[1], 'Cập nhật tài khoản thành công'))
    renderPage()
    const row = await rowOf('Trần Thị Bình')
    await userEvent.click(within(row).getByRole('button', { name: 'Chỉnh sửa tài khoản Trần Thị Bình' }))
    const dialog = await screen.findByRole('dialog', { name: 'Cập nhật tài khoản' })

    expect(within(dialog).getByLabelText(/^Họ và tên/)).toHaveValue('Trần Thị Bình')
    expect(within(dialog).getByLabelText(/^Số điện thoại/)).toHaveValue('')
    expect(within(dialog).queryByLabelText(/^Tên đăng nhập/)).not.toBeInTheDocument()
    expect(within(dialog).queryByLabelText(/^Email/)).not.toBeInTheDocument()
    expect(within(dialog).queryByLabelText(/^Mật khẩu ban đầu/)).not.toBeInTheDocument()
    const roles = within(dialog).getByRole('group', { name: 'Vai trò' })
    expect(within(roles).getByRole('checkbox', { name: /^Nhân viên bán hàng/ })).toBeChecked()
    expect(within(roles).getByRole('checkbox', { name: /^Kế toán/ })).toBeChecked()
    expect(within(roles).getByRole('checkbox', { name: /^Nhân sự/ })).not.toBeChecked()
    // Hồ sơ đã liên kết với tài khoản này được chọn sẵn
    await waitFor(() =>
      expect(within(dialog).getByRole('combobox', { name: 'Hồ sơ nhân viên' })).toHaveValue(
        'NV002 · Trần Thị Bình · binh@congty.vn'
      )
    )
    expect(within(dialog).queryByText('Thay đổi vai trò sẽ thu hồi phiên đăng nhập cũ')).not.toBeInTheDocument()

    await userEvent.click(within(roles).getByRole('checkbox', { name: /^Kế toán/ }))
    expect(within(dialog).getByText('Thay đổi vai trò sẽ thu hồi phiên đăng nhập cũ')).toBeInTheDocument()
    await userEvent.type(within(dialog).getByLabelText(/^Số điện thoại/), '0912345678')

    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() =>
      expect(svc.update).toHaveBeenCalledWith(2, {
        fullname: 'Trần Thị Bình',
        phone: '0912345678',
        roles: ['SALES_STAFF'],
        employeeId: 6
      })
    )
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Cập nhật tài khoản' })).not.toBeInTheDocument())
    expect(await screen.findByText('Cập nhật tài khoản thành công')).toBeInTheDocument()
  })

  it('bỏ hết vai trò thì báo lỗi và không gửi', async () => {
    renderPage()
    const row = await rowOf('Trần Thị Bình')
    await userEvent.click(within(row).getByRole('button', { name: 'Chỉnh sửa tài khoản Trần Thị Bình' }))
    const dialog = await screen.findByRole('dialog', { name: 'Cập nhật tài khoản' })
    await userEvent.click(within(dialog).getByRole('checkbox', { name: /^Nhân viên bán hàng/ }))
    await userEvent.click(within(dialog).getByRole('checkbox', { name: /^Kế toán/ }))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))
    expect(await within(dialog).findByText('Vui lòng chọn ít nhất một vai trò')).toBeInTheDocument()
    expect(svc.update).not.toHaveBeenCalled()
  })

  it('sửa chính mình thì cảnh báo và đổi vai trò thì nhắc đăng nhập lại', async () => {
    svc.update.mockImplementation(() => ok(USERS[0], 'Cập nhật tài khoản thành công'))
    renderPage()
    const row = await rowOf('Lê Chủ Shop')
    await userEvent.click(within(row).getByRole('button', { name: 'Chỉnh sửa tài khoản Lê Chủ Shop' }))
    const dialog = await screen.findByRole('dialog', { name: 'Cập nhật tài khoản' })
    expect(within(dialog).getByText('Bạn đang cập nhật tài khoản của chính mình')).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('checkbox', { name: /^Quản trị viên/ }))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() =>
      expect(svc.update).toHaveBeenCalledWith(1, expect.objectContaining({ roles: ['ADMIN', 'OWNER'] }))
    )
    expect(
      await screen.findByText('Vai trò của bạn đã thay đổi. Hãy đăng nhập lại để áp dụng đầy đủ quyền mới.')
    ).toBeInTheDocument()
  })
})

describe('khóa, mở khóa, vô hiệu hoá', () => {
  it('khóa hỏi qua useConfirm; Hủy thì không gọi, Khóa thì gọi và tải lại', async () => {
    svc.lock.mockImplementation(() => ok(null, 'Đã khóa tài khoản'))
    renderPage()
    const row = await rowOf('Trần Thị Bình')

    await userEvent.click(within(row).getByRole('button', { name: 'Khóa tài khoản Trần Thị Bình' }))
    let confirm = await screen.findByRole('dialog', { name: 'Khóa tài khoản "Trần Thị Bình"?' })
    expect(
      within(confirm).getByText(
        'Người dùng sẽ bị đăng xuất khỏi mọi phiên đang hoạt động và không thể đăng nhập cho đến khi được mở khóa.'
      )
    ).toBeInTheDocument()
    await userEvent.click(within(confirm).getByRole('button', { name: 'Hủy' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(svc.lock).not.toHaveBeenCalled()

    const callsBefore = listCalls().length
    await userEvent.click(within(row).getByRole('button', { name: 'Khóa tài khoản Trần Thị Bình' }))
    confirm = await screen.findByRole('dialog', { name: 'Khóa tài khoản "Trần Thị Bình"?' })
    await userEvent.click(within(confirm).getByRole('button', { name: 'Khóa' }))
    await waitFor(() => expect(svc.lock).toHaveBeenCalledWith(2))
    expect(await screen.findByText('Đã khóa tài khoản')).toBeInTheDocument()
    await waitFor(() => expect(listCalls().length).toBeGreaterThan(callsBefore))
  })

  it('mở khóa tài khoản đang khóa', async () => {
    svc.unlock.mockImplementation(() => ok(null, 'Đã mở khóa tài khoản'))
    renderPage()
    const row = await rowOf('Phan Quản Trị')
    await userEvent.click(within(row).getByRole('button', { name: 'Mở khóa tài khoản Phan Quản Trị' }))
    const confirm = await screen.findByRole('dialog', { name: 'Mở khóa tài khoản "Phan Quản Trị"?' })
    expect(
      within(confirm).getByText(
        'Tài khoản sẽ có thể đăng nhập lại bình thường. Hệ thống sẽ gửi email thông báo cho người dùng.'
      )
    ).toBeInTheDocument()
    await userEvent.click(within(confirm).getByRole('button', { name: 'Mở khóa' }))
    await waitFor(() => expect(svc.unlock).toHaveBeenCalledWith(3))
    expect(svc.lock).not.toHaveBeenCalled()
    expect(await screen.findByText('Đã mở khóa tài khoản')).toBeInTheDocument()
  })

  it('kích hoạt lại tài khoản đã vô hiệu hoá; không còn nút vô hiệu hoá', async () => {
    svc.unlock.mockImplementation(() => ok(null, 'Đã kích hoạt tài khoản'))
    renderPage()
    const row = await rowOf('Đỗ Văn Nghỉ')
    expect(within(row).queryByRole('button', { name: /^Vô hiệu hoá/ })).not.toBeInTheDocument()
    await userEvent.click(within(row).getByRole('button', { name: 'Kích hoạt tài khoản Đỗ Văn Nghỉ' }))
    const confirm = await screen.findByRole('dialog', { name: 'Kích hoạt tài khoản "Đỗ Văn Nghỉ"?' })
    await userEvent.click(within(confirm).getByRole('button', { name: 'Kích hoạt' }))
    await waitFor(() => expect(svc.unlock).toHaveBeenCalledWith(4))
  })

  it('vô hiệu hoá hỏi xác nhận rồi gọi service', async () => {
    svc.deactivate.mockImplementation(() => ok(null, 'Đã vô hiệu hoá tài khoản'))
    renderPage()
    const row = await rowOf('Trần Thị Bình')
    await userEvent.click(within(row).getByRole('button', { name: 'Vô hiệu hoá tài khoản Trần Thị Bình' }))
    const confirm = await screen.findByRole('dialog', { name: 'Vô hiệu hoá tài khoản "Trần Thị Bình"?' })
    expect(
      within(confirm).getByText(
        'Tài khoản sẽ bị đăng xuất khỏi mọi phiên đang hoạt động và không thể đăng nhập. Dữ liệu vẫn được giữ lại và có thể kích hoạt lại sau.'
      )
    ).toBeInTheDocument()
    await userEvent.click(within(confirm).getByRole('button', { name: 'Vô hiệu hoá' }))
    await waitFor(() => expect(svc.deactivate).toHaveBeenCalledWith(2))
    expect(await screen.findByText('Đã vô hiệu hoá tài khoản')).toBeInTheDocument()
  })

  it('lỗi khi khóa thì báo lỗi từ service', async () => {
    svc.lock.mockImplementation(() => apiError('Không thể khóa tài khoản này'))
    renderPage()
    const row = await rowOf('Trần Thị Bình')
    await userEvent.click(within(row).getByRole('button', { name: 'Khóa tài khoản Trần Thị Bình' }))
    const confirm = await screen.findByRole('dialog', { name: 'Khóa tài khoản "Trần Thị Bình"?' })
    await userEvent.click(within(confirm).getByRole('button', { name: 'Khóa' }))
    expect(await screen.findByText('Không thể khóa tài khoản này')).toBeInTheDocument()
  })
})
