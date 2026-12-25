// Test trang Nhân viên: mock employeeService, bọc ToastProvider + ConfirmProvider giống Root.tsx.
// Chỉ giả lập Date (không giả lập setTimeout) để "hôm nay" cố định là 15/11/2026 mà userEvent vẫn chạy bình thường.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { Employee } from '@/shared/types/employee.type'
import EmployeesPage from './index'

const svc = vi.hoisted(() => ({
  getList: vi.fn(),
  create: vi.fn(),
  update: vi.fn(),
  delete: vi.fn(),
  replaceContract: vi.fn(),
  linkUser: vi.fn(),
  unlink: vi.fn()
}))

vi.mock('@/shared/services/employee.service', () => ({ default: svc }))

const EMP_AN: Employee = {
  id: 1,
  code: 'NV001',
  fullName: 'Nguyễn Văn An',
  dob: '1990-01-20',
  gender: 'MALE',
  idNumber: '012345678901',
  address: 'Hà Nội',
  phone: '0912345678',
  email: 'an@congty.vn',
  department: 'Kế toán',
  position: 'Kế toán viên',
  contractType: 'FIXED_TERM',
  startDate: '2024-03-01',
  endDate: null,
  baseSalary: 10000000,
  insuranceNo: 'BH001',
  insuranceJoinDate: '2024-04-01',
  personalTaxCode: '0123456789',
  bankAccount: '1903000001',
  dependentsCount: 1,
  insuranceSalary: 8000000,
  urlContract: 'https://files.example.com/hd-nv001.pdf',
  photoUrl: null,
  userId: null,
  accountUsername: null
}

const EMP_BINH: Employee = {
  ...EMP_AN,
  id: 2,
  code: 'NV002',
  fullName: 'Trần Thị Bình',
  email: 'binh@congty.vn',
  department: 'Kho',
  position: null,
  contractType: 'PROBATION',
  startDate: '2026-10-01',
  baseSalary: 7000000,
  urlContract: null,
  userId: 5,
  accountUsername: 'nv002'
}

const EMP_CUONG: Employee = {
  ...EMP_AN,
  id: 3,
  code: 'NV003',
  fullName: 'Lê Văn Cường',
  email: null,
  department: null,
  position: null,
  contractType: 'INDEFINITE',
  endDate: '2026-09-30',
  dependentsCount: null,
  insuranceSalary: null,
  urlContract: null
}

const pageOf = (content: Employee[], totalElements = content.length) => ({
  content,
  totalElements,
  totalPages: Math.max(1, Math.ceil(totalElements / 10)),
  number: 0,
  size: 10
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
        <EmployeesPage />
      </ConfirmProvider>
    </ToastProvider>
  )

// Nhãn ô bắt buộc có thêm dấu * phía sau
const lbl = (text: string) => new RegExp(`^${text.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&')}\\*?$`)
const rowOf = async (text: string) => (await screen.findByText(text)).closest('tr') as HTMLElement
const dialogNamed = (name: string) => screen.findByRole('dialog', { name })
const CONTRACT_ACCEPT = '.pdf,.jpg,.jpeg,.png,.webp'
const PHOTO_ACCEPT = 'image/jpeg,image/png,image/webp'
const fileInput = (accept: string) =>
  document.querySelector<HTMLInputElement>(`input[type=file][accept="${accept}"]`) as HTMLInputElement

// Gõ vào ô rồi rời ô (DatePicker, MoneyInput, NumberInput chỉ nhận giá trị khi rời ô)
const typeAndLeave = async (input: HTMLElement, text: string) => {
  await userEvent.clear(input)
  if (text) await userEvent.type(input, text)
  await userEvent.tab()
}

const lastCreatePayload = () => svc.create.mock.calls[svc.create.mock.calls.length - 1]
const lastUpdateCall = () => svc.update.mock.calls[svc.update.mock.calls.length - 1]

beforeEach(() => {
  vi.clearAllMocks()
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date(2026, 10, 15, 9, 0, 0))
  svc.getList.mockImplementation(() => ok(pageOf([EMP_AN, EMP_BINH, EMP_CUONG])))
  svc.create.mockImplementation(() => ok(EMP_AN))
  svc.update.mockImplementation(() => ok(EMP_AN))
  svc.delete.mockImplementation(() => ok(null))
  svc.replaceContract.mockImplementation(() => ok(EMP_AN))
  svc.linkUser.mockImplementation(() => ok(null))
  svc.unlink.mockImplementation(() => ok(null))
})

afterEach(() => {
  vi.useRealTimers()
})

describe('danh sách', () => {
  it('tải trang đầu và hiện thông tin nhân viên, hợp đồng, tài khoản, lương', async () => {
    renderPage()
    const an = await rowOf('Nguyễn Văn An')
    expect(svc.getList).toHaveBeenCalledWith({ page: 0, size: 10, search: undefined, contractType: undefined })

    expect(within(an).getByText('NV001')).toBeInTheDocument()
    expect(within(an).getByText('an@congty.vn')).toBeInTheDocument()
    expect(within(an).getByText('Kế toán viên')).toBeInTheDocument()
    expect(within(an).getByText('Có thời hạn')).toBeInTheDocument()
    expect(within(an).getByText('01/03/2024')).toBeInTheDocument()
    expect(within(an).getByTitle('10.000.000 đ')).toBeInTheDocument()
    expect(within(an).getByRole('link', { name: /Xem \/ tải/ })).toHaveAttribute('href', EMP_AN.urlContract)
    expect(within(an).getByText('Chưa liên kết')).toBeInTheDocument()
    expect(within(an).getByRole('button', { name: 'Liên kết tài khoản' })).toBeInTheDocument()

    const binh = await rowOf('Trần Thị Bình')
    expect(within(binh).getByText('Thử việc')).toBeInTheDocument()
    expect(within(binh).getByText('Đã liên kết')).toBeInTheDocument()
    expect(within(binh).getByText('nv002')).toBeInTheDocument()
    expect(within(binh).getByText('Chưa cập nhật')).toBeInTheDocument()
    expect(within(binh).getByText('Chưa tải lên')).toBeInTheDocument()
    expect(within(binh).getByRole('button', { name: 'Gỡ liên kết tài khoản' })).toBeInTheDocument()

    const cuong = await rowOf('Lê Văn Cường')
    expect(within(cuong).getByText('Chưa có email')).toBeInTheDocument()
    expect(within(cuong).getByText('Không thời hạn')).toBeInTheDocument()
    expect(within(cuong).getByRole('button', { name: 'Bổ sung email' })).toBeInTheDocument()
    expect(within(cuong).queryByRole('button', { name: 'Gỡ liên kết tài khoản' })).not.toBeInTheDocument()
  })

  it('thẻ số liệu: tổng từ server, đang làm, thử việc và số phòng ban trong trang', async () => {
    svc.getList.mockImplementation(() => ok(pageOf([EMP_AN, EMP_BINH, EMP_CUONG], 25)))
    renderPage()
    await rowOf('Nguyễn Văn An')
    const card = (label: string) =>
      screen
        .getAllByText(label)
        .map((el) => el.closest('.sb-stat'))
        .find(Boolean) as HTMLElement
    expect(card('Tổng nhân viên')).toHaveTextContent('25')
    // Cường đã có ngày nghỉ việc nên không tính là đang làm
    expect(card('Đang làm việc')).toHaveTextContent('2')
    expect(card('Thử việc')).toHaveTextContent('1')
    // Kế toán, Kho (Cường không có phòng ban)
    expect(card('Phòng ban')).toHaveTextContent('2')
  })

  it('cột Thao tác dính bên phải để không bị cắt khi bảng rộng hơn màn hình (kiểm tra Đợt 7)', async () => {
    renderPage()
    const row = await rowOf('Nguyễn Văn An')
    expect(screen.getByRole('columnheader', { name: 'Thao tác' })).toHaveClass('sb-col-sticky-right')
    expect(within(row).getByRole('button', { name: 'Sửa thông tin' }).closest('td')).toHaveClass('sb-col-sticky-right')
  })

  it('danh sách trống hiện câu cũ', async () => {
    svc.getList.mockImplementation(() => ok(pageOf([])))
    renderPage()
    expect(await screen.findByText('Chưa có nhân viên nào')).toBeInTheDocument()
  })

  it('lỗi tải báo câu cũ', async () => {
    svc.getList.mockImplementation(() => apiError('Máy chủ đang bận'))
    renderPage()
    expect(await screen.findByText('Không tải được danh sách nhân viên')).toBeInTheDocument()
  })

  it('tìm kiếm khi nhấn Enter, lọc loại hợp đồng về trang đầu, Xóa bộ lọc trả lại như cũ', async () => {
    renderPage()
    await rowOf('Nguyễn Văn An')

    const search = screen.getByPlaceholderText('Tìm theo tên hoặc mã nhân viên')
    await userEvent.type(search, '  An  ')
    // Chưa nhấn Enter thì chưa tìm
    expect(svc.getList).toHaveBeenCalledTimes(1)
    await userEvent.type(search, '{Enter}')
    await waitFor(() =>
      expect(svc.getList).toHaveBeenLastCalledWith({ page: 0, size: 10, search: 'An', contractType: undefined })
    )

    await userEvent.selectOptions(screen.getByLabelText(lbl('Loại hợp đồng')), 'PROBATION')
    await waitFor(() =>
      expect(svc.getList).toHaveBeenLastCalledWith({ page: 0, size: 10, search: 'An', contractType: 'PROBATION' })
    )

    await userEvent.click(screen.getByRole('button', { name: 'Xóa bộ lọc' }))
    await waitFor(() =>
      expect(svc.getList).toHaveBeenLastCalledWith({ page: 0, size: 10, search: undefined, contractType: undefined })
    )
    expect(search).toHaveValue('')
    expect(screen.queryByRole('button', { name: 'Xóa bộ lọc' })).not.toBeInTheDocument()
  })

  it('phân trang và đổi số dòng gọi lại service đúng trang (đếm từ 0)', async () => {
    svc.getList.mockImplementation(() => ok(pageOf([EMP_AN, EMP_BINH, EMP_CUONG], 25)))
    renderPage()
    await rowOf('Nguyễn Văn An')
    expect(screen.getByText(/25 nhân viên/)).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Trang sau' }))
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(expect.objectContaining({ page: 1, size: 10 })))

    await userEvent.selectOptions(screen.getByLabelText(lbl('Số dòng mỗi trang')), '20')
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(expect.objectContaining({ page: 0, size: 20 })))
  })

  it('nút Tải lại gọi lại service', async () => {
    renderPage()
    await rowOf('Nguyễn Văn An')
    await userEvent.click(screen.getByRole('button', { name: 'Tải lại' }))
    await waitFor(() => expect(svc.getList).toHaveBeenCalledTimes(2))
  })
})

describe('thêm nhân viên', () => {
  const openCreate = async () => {
    renderPage()
    await rowOf('Nguyễn Văn An')
    await userEvent.click(screen.getByRole('button', { name: 'Thêm nhân viên' }))
    return dialogNamed('Thêm nhân viên')
  }

  it('báo các trường bắt buộc bằng câu cũ và không gửi', async () => {
    const dialog = await openCreate()
    // Mặc định: thử việc, ngày bắt đầu là hôm nay, không tạo tài khoản
    expect(within(dialog).getByLabelText(lbl('Loại hợp đồng'))).toHaveValue('PROBATION')
    expect(within(dialog).getByLabelText(lbl('Ngày bắt đầu'))).toHaveValue('15/11/2026')
    expect(within(dialog).getByRole('switch', { name: 'Tạo tài khoản đăng nhập' })).not.toBeChecked()
    expect(within(dialog).queryByText('Vai trò tài khoản')).not.toBeInTheDocument()
    // Form thêm mới không có ô ngày nghỉ việc
    expect(within(dialog).queryByLabelText(lbl('Ngày nghỉ việc'))).not.toBeInTheDocument()

    await typeAndLeave(within(dialog).getByLabelText(lbl('Ngày bắt đầu')), '')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo nhân viên' }))
    expect(await within(dialog).findByText('Nhập họ tên')).toBeInTheDocument()
    expect(within(dialog).getByText('Chọn ngày bắt đầu')).toBeInTheDocument()
    expect(within(dialog).getByText('Nhập lương cơ bản')).toBeInTheDocument()
    expect(svc.create).not.toHaveBeenCalled()
  })

  it('báo sai định dạng email, SĐT, CCCD, mã số thuế bằng câu cũ', async () => {
    const dialog = await openCreate()
    await userEvent.type(within(dialog).getByLabelText(lbl('Họ tên')), 'Phạm Thị Dung')
    await typeAndLeave(within(dialog).getByLabelText(lbl('Lương cơ bản')), '9000000')
    await userEvent.type(within(dialog).getByLabelText(lbl('Email')), 'dung@')
    await userEvent.type(within(dialog).getByLabelText(lbl('Số điện thoại')), '912345678')
    await userEvent.type(within(dialog).getByLabelText(lbl('Số CMND/CCCD')), '12345')
    await userEvent.type(within(dialog).getByLabelText(lbl('Mã số thuế cá nhân')), '12345678901')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo nhân viên' }))

    expect(await within(dialog).findByText('Email không hợp lệ')).toBeInTheDocument()
    expect(within(dialog).getByText('SĐT 10 số bắt đầu bằng 0')).toBeInTheDocument()
    expect(within(dialog).getByText('CMND/CCCD phải là 9 hoặc 12 số')).toBeInTheDocument()
    expect(within(dialog).getByText('Mã số thuế phải là 10 hoặc 13 số')).toBeInTheDocument()
    expect(svc.create).not.toHaveBeenCalled()
  })

  it('gửi payload đúng tên trường, ngày dạng YYYY-MM-DD, ô trống thành null/undefined như cũ', async () => {
    const dialog = await openCreate()
    await userEvent.type(within(dialog).getByLabelText(lbl('Họ tên')), '  Phạm Thị Dung  ')
    await typeAndLeave(within(dialog).getByLabelText(lbl('Ngày sinh')), '05/07/1995')
    await userEvent.selectOptions(within(dialog).getByLabelText(lbl('Giới tính')), 'FEMALE')
    await userEvent.type(within(dialog).getByLabelText(lbl('Email')), 'dung@congty.vn')
    await userEvent.type(within(dialog).getByLabelText(lbl('Phòng ban')), ' Kho ')
    await typeAndLeave(within(dialog).getByLabelText(lbl('Ngày bắt đầu')), '01/12/2026')
    await userEvent.selectOptions(within(dialog).getByLabelText(lbl('Loại hợp đồng')), 'INDEFINITE')
    await typeAndLeave(within(dialog).getByLabelText(lbl('Lương cơ bản')), '12500000')
    await typeAndLeave(within(dialog).getByLabelText(lbl('Ngày tham gia BHXH')), '02/12/2026')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo nhân viên' }))

    await waitFor(() => expect(svc.create).toHaveBeenCalledTimes(1))
    const [payload, contractFile, photoFile] = lastCreatePayload()
    expect(payload).toEqual({
      fullName: 'Phạm Thị Dung',
      dob: '1995-07-05',
      gender: 'FEMALE',
      idNumber: null,
      address: undefined,
      phone: undefined,
      email: 'dung@congty.vn',
      department: 'Kho',
      position: undefined,
      startDate: '2026-12-01',
      contractType: 'INDEFINITE',
      baseSalary: 12500000,
      insuranceNo: undefined,
      insuranceJoinDate: '2026-12-02',
      personalTaxCode: null,
      bankAccount: undefined,
      dependentsCount: 0,
      insuranceSalary: null,
      createAccount: false,
      roleCodes: []
    })
    expect(contractFile).toBeNull()
    expect(photoFile).toBeNull()
    expect(await screen.findByText('Tạo nhân viên thành công')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Thêm nhân viên' })).not.toBeInTheDocument())
    await waitFor(() => expect(svc.getList).toHaveBeenCalledTimes(2))
  })

  it('bật tạo tài khoản thì bắt chọn vai trò và gửi đúng mảng vai trò', async () => {
    const dialog = await openCreate()
    await userEvent.type(within(dialog).getByLabelText(lbl('Họ tên')), 'Phạm Thị Dung')
    await typeAndLeave(within(dialog).getByLabelText(lbl('Lương cơ bản')), '9000000')
    await userEvent.click(within(dialog).getByRole('switch', { name: 'Tạo tài khoản đăng nhập' }))
    expect(within(dialog).getByText('Vai trò tài khoản')).toBeInTheDocument()

    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo nhân viên' }))
    expect(await within(dialog).findByText('Chọn ít nhất một vai trò')).toBeInTheDocument()
    expect(svc.create).not.toHaveBeenCalled()

    await userEvent.click(within(dialog).getByRole('checkbox', { name: 'Kế toán' }))
    await userEvent.click(within(dialog).getByRole('checkbox', { name: 'Nhân viên kho' }))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo nhân viên' }))
    await waitFor(() => expect(svc.create).toHaveBeenCalledTimes(1))
    const [payload] = lastCreatePayload()
    expect(payload.createAccount).toBe(true)
    expect(payload.roleCodes).toEqual(['ACCOUNTANT', 'WAREHOUSE_STAFF'])
  })

  it('ô ngày hoặc ô tiền gõ sai thì báo lỗi và không cho lưu', async () => {
    const dialog = await openCreate()
    await userEvent.type(within(dialog).getByLabelText(lbl('Họ tên')), 'Phạm Thị Dung')
    await typeAndLeave(within(dialog).getByLabelText(lbl('Lương cơ bản')), '9000000')
    await typeAndLeave(within(dialog).getByLabelText(lbl('Ngày sinh')), '31/02/1995')
    expect(await within(dialog).findByText('Ngày không hợp lệ, nhập theo dạng DD/MM/YYYY')).toBeInTheDocument()
    const save = within(dialog).getByRole('button', { name: 'Tạo nhân viên' })
    expect(save).toBeDisabled()

    await typeAndLeave(within(dialog).getByLabelText(lbl('Ngày sinh')), '')
    expect(save).toBeEnabled()

    await typeAndLeave(within(dialog).getByLabelText(lbl('Lương đóng BHXH')), 'abc')
    expect(await within(dialog).findByText('Giá trị không hợp lệ')).toBeInTheDocument()
    expect(save).toBeDisabled()
    await typeAndLeave(within(dialog).getByLabelText(lbl('Số người phụ thuộc')), '-1')
    expect(await within(dialog).findByText('Giá trị tối thiểu là 0')).toBeInTheDocument()

    await typeAndLeave(within(dialog).getByLabelText(lbl('Lương đóng BHXH')), '7000000')
    await typeAndLeave(within(dialog).getByLabelText(lbl('Số người phụ thuộc')), '2')
    expect(save).toBeEnabled()
    await userEvent.click(save)
    await waitFor(() => expect(svc.create).toHaveBeenCalledTimes(1))
    const [payload] = lastCreatePayload()
    expect(payload.insuranceSalary).toBe(7000000)
    expect(payload.dependentsCount).toBe(2)
  })

  it('gửi kèm hợp đồng và ảnh đã chọn; tệp quá 5MB báo câu cũ và không nhận', async () => {
    const dialog = await openCreate()
    await userEvent.type(within(dialog).getByLabelText(lbl('Họ tên')), 'Phạm Thị Dung')
    await typeAndLeave(within(dialog).getByLabelText(lbl('Lương cơ bản')), '9000000')

    const big = new File(['x'], 'hd-lon.pdf', { type: 'application/pdf' })
    Object.defineProperty(big, 'size', { value: 5 * 1024 * 1024 + 1 })
    await userEvent.upload(fileInput(CONTRACT_ACCEPT), big)
    expect(await screen.findByText('Kích thước tệp không được vượt quá 5MB')).toBeInTheDocument()
    expect(within(dialog).queryByText('hd-lon.pdf')).not.toBeInTheDocument()

    const contract = new File(['pdf'], 'hop-dong.pdf', { type: 'application/pdf' })
    const photo = new File(['img'], 'chan-dung.png', { type: 'image/png' })
    await userEvent.upload(fileInput(CONTRACT_ACCEPT), contract)
    await userEvent.upload(fileInput(PHOTO_ACCEPT), photo)
    expect(within(dialog).getByText('hop-dong.pdf')).toBeInTheDocument()
    expect(within(dialog).getByText('chan-dung.png')).toBeInTheDocument()

    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo nhân viên' }))
    await waitFor(() => expect(svc.create).toHaveBeenCalledTimes(1))
    const [, contractFile, photoFile] = lastCreatePayload()
    expect(contractFile).toBe(contract)
    expect(photoFile).toBe(photo)
  })

  it('lỗi từ server hiện câu của backend và giữ hộp thoại', async () => {
    svc.create.mockImplementationOnce(() => apiError('Email đã tồn tại'))
    const dialog = await openCreate()
    await userEvent.type(within(dialog).getByLabelText(lbl('Họ tên')), 'Phạm Thị Dung')
    await typeAndLeave(within(dialog).getByLabelText(lbl('Lương cơ bản')), '9000000')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo nhân viên' }))
    expect(await screen.findByText('Email đã tồn tại')).toBeInTheDocument()
    expect(screen.getByRole('dialog', { name: 'Thêm nhân viên' })).toBeInTheDocument()
  })
})

describe('sửa nhân viên', () => {
  const openEdit = async (name = 'Nguyễn Văn An') => {
    renderPage()
    const row = await rowOf(name)
    await userEvent.click(within(row).getByRole('button', { name: 'Sửa thông tin' }))
    return dialogNamed('Cập nhật nhân viên')
  }

  it('điền sẵn toàn bộ hồ sơ', async () => {
    const dialog = await openEdit()
    const field = (label: string) => within(dialog).getByLabelText(lbl(label))
    expect(field('Họ tên')).toHaveValue('Nguyễn Văn An')
    expect(field('Ngày sinh')).toHaveValue('20/01/1990')
    expect(field('Giới tính')).toHaveValue('MALE')
    expect(field('Số CMND/CCCD')).toHaveValue('012345678901')
    expect(field('Số điện thoại')).toHaveValue('0912345678')
    expect(field('Email')).toHaveValue('an@congty.vn')
    expect(field('Địa chỉ')).toHaveValue('Hà Nội')
    expect(field('Phòng ban')).toHaveValue('Kế toán')
    expect(field('Chức vụ')).toHaveValue('Kế toán viên')
    expect(field('Ngày bắt đầu')).toHaveValue('01/03/2024')
    expect(field('Ngày nghỉ việc')).toHaveValue('')
    expect(field('Loại hợp đồng')).toHaveValue('FIXED_TERM')
    expect(field('Lương cơ bản')).toHaveValue('10.000.000')
    expect(field('Lương đóng BHXH')).toHaveValue('8.000.000')
    expect(field('Số người phụ thuộc')).toHaveValue('1')
    expect(field('Số sổ BHXH')).toHaveValue('BH001')
    expect(field('Ngày tham gia BHXH')).toHaveValue('01/04/2024')
    expect(field('Mã số thuế cá nhân')).toHaveValue('0123456789')
    expect(field('Số tài khoản ngân hàng')).toHaveValue('1903000001')
    expect(within(dialog).getByText('Nhân viên chưa có tài khoản đăng nhập')).toBeInTheDocument()
    expect(within(dialog).queryByRole('switch')).not.toBeInTheDocument()
    expect(within(dialog).getByRole('link', { name: 'Xem / tải hiện tại' })).toHaveAttribute('href', EMP_AN.urlContract)
  })

  it('lưu gửi payload cập nhật với ngày YYYY-MM-DD và endDate null khi bỏ trống', async () => {
    const dialog = await openEdit()
    await typeAndLeave(within(dialog).getByLabelText(lbl('Lương cơ bản')), '11000000')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))

    await waitFor(() => expect(svc.update).toHaveBeenCalledTimes(1))
    const [id, payload, photo] = lastUpdateCall()
    expect(id).toBe(1)
    expect(payload).toEqual({
      fullName: 'Nguyễn Văn An',
      dob: '1990-01-20',
      gender: 'MALE',
      idNumber: '012345678901',
      address: 'Hà Nội',
      phone: '0912345678',
      email: 'an@congty.vn',
      department: 'Kế toán',
      position: 'Kế toán viên',
      startDate: '2024-03-01',
      endDate: null,
      contractType: 'FIXED_TERM',
      baseSalary: 11000000,
      insuranceNo: 'BH001',
      insuranceJoinDate: '2024-04-01',
      personalTaxCode: '0123456789',
      bankAccount: '1903000001',
      dependentsCount: 1,
      insuranceSalary: 8000000
    })
    expect(photo).toBeNull()
    expect(svc.replaceContract).not.toHaveBeenCalled()
    expect(await screen.findByText('Cập nhật nhân viên thành công')).toBeInTheDocument()
  })

  it('ngày nghỉ việc trước ngày bắt đầu báo câu cũ; hợp lệ thì gửi đúng ngày', async () => {
    const dialog = await openEdit()
    await typeAndLeave(within(dialog).getByLabelText(lbl('Ngày nghỉ việc')), '28/02/2024')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))
    expect(await within(dialog).findByText('Ngày nghỉ việc phải sau hoặc bằng ngày bắt đầu')).toBeInTheDocument()
    expect(svc.update).not.toHaveBeenCalled()

    await typeAndLeave(within(dialog).getByLabelText(lbl('Ngày nghỉ việc')), '01/03/2024')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() => expect(svc.update).toHaveBeenCalledTimes(1))
    expect(lastUpdateCall()[1].endDate).toBe('2024-03-01')
  })

  it('nhân viên đã có ngày nghỉ, không có số người phụ thuộc: điền endDate và 0', async () => {
    const dialog = await openEdit('Lê Văn Cường')
    expect(within(dialog).getByLabelText(lbl('Ngày nghỉ việc'))).toHaveValue('30/09/2026')
    expect(within(dialog).getByLabelText(lbl('Số người phụ thuộc'))).toHaveValue('0')
    expect(within(dialog).getByLabelText(lbl('Lương đóng BHXH'))).toHaveValue('')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() => expect(svc.update).toHaveBeenCalledTimes(1))
    const [, payload] = lastUpdateCall()
    expect(payload.endDate).toBe('2026-09-30')
    expect(payload.email).toBeUndefined()
    expect(payload.dependentsCount).toBe(0)
    expect(payload.insuranceSalary).toBeNull()
  })

  it('nhân viên đã liên kết hiện tên tài khoản', async () => {
    const dialog = await openEdit('Trần Thị Bình')
    expect(within(dialog).getByText('Đã liên kết tài khoản: nv002')).toBeInTheDocument()
  })

  it('thay hợp đồng gọi replaceContract sau update; lỗi tải hợp đồng thì cảnh báo câu cũ', async () => {
    svc.replaceContract.mockImplementationOnce(() => apiError('Lỗi lưu tệp'))
    const dialog = await openEdit()
    const contract = new File(['pdf'], 'hd-moi.pdf', { type: 'application/pdf' })
    await userEvent.upload(fileInput(CONTRACT_ACCEPT), contract)
    // Đã chọn tệp mới thì ẩn link xem hợp đồng hiện tại
    expect(within(dialog).queryByRole('link', { name: 'Xem / tải hiện tại' })).not.toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))

    await waitFor(() => expect(svc.replaceContract).toHaveBeenCalledWith(1, contract))
    expect(svc.update).toHaveBeenCalledTimes(1)
    expect(
      await screen.findByText('Đã lưu hồ sơ nhưng tải hợp đồng thất bại. Mở lại nhân viên để thử tải lại.')
    ).toBeInTheDocument()
    expect(screen.queryByText('Cập nhật nhân viên thành công')).not.toBeInTheDocument()
  })

  it('Bổ sung email mở form sửa của nhân viên chưa có email', async () => {
    renderPage()
    const row = await rowOf('Lê Văn Cường')
    await userEvent.click(within(row).getByRole('button', { name: 'Bổ sung email' }))
    const dialog = await dialogNamed('Cập nhật nhân viên')
    expect(within(dialog).getByLabelText(lbl('Họ tên'))).toHaveValue('Lê Văn Cường')
  })
})

describe('xóa và gỡ liên kết', () => {
  it('xóa hỏi xác nhận; Hủy thì không gọi, Xóa thì gọi service và tải lại', async () => {
    renderPage()
    const row = await rowOf('Nguyễn Văn An')

    await userEvent.click(within(row).getByRole('button', { name: 'Xóa nhân viên' }))
    let confirm = await dialogNamed('Xóa nhân viên này?')
    expect(within(confirm).getByText('Hồ sơ sẽ bị xóa mềm nếu đã có chấm công/lương.')).toBeInTheDocument()
    await userEvent.click(within(confirm).getByRole('button', { name: 'Hủy' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(svc.delete).not.toHaveBeenCalled()

    await userEvent.click(within(row).getByRole('button', { name: 'Xóa nhân viên' }))
    confirm = await dialogNamed('Xóa nhân viên này?')
    await userEvent.click(within(confirm).getByRole('button', { name: 'Xóa' }))
    await waitFor(() => expect(svc.delete).toHaveBeenCalledWith(1))
    expect(await screen.findByText('Xóa nhân viên thành công')).toBeInTheDocument()
    await waitFor(() => expect(svc.getList).toHaveBeenCalledTimes(2))
  })

  it('xóa dòng cuối của trang sau thì lùi về trang trước', async () => {
    svc.getList.mockImplementation(({ page }: { page: number }) =>
      ok(page === 0 ? pageOf([EMP_AN, EMP_BINH, EMP_CUONG], 11) : { ...pageOf([EMP_CUONG], 11), number: 1 })
    )
    renderPage()
    await rowOf('Nguyễn Văn An')
    await userEvent.click(screen.getByRole('button', { name: 'Trang sau' }))
    await waitFor(() => expect(screen.queryByText('Nguyễn Văn An')).not.toBeInTheDocument())
    const row = await rowOf('Lê Văn Cường')
    await userEvent.click(within(row).getByRole('button', { name: 'Xóa nhân viên' }))
    await userEvent.click(within(await dialogNamed('Xóa nhân viên này?')).getByRole('button', { name: 'Xóa' }))
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(expect.objectContaining({ page: 0 })))
  })

  it('xóa lỗi báo câu cũ', async () => {
    svc.delete.mockImplementationOnce(() => apiError('Không xóa được'))
    renderPage()
    const row = await rowOf('Nguyễn Văn An')
    await userEvent.click(within(row).getByRole('button', { name: 'Xóa nhân viên' }))
    await userEvent.click(within(await dialogNamed('Xóa nhân viên này?')).getByRole('button', { name: 'Xóa' }))
    expect(await screen.findByText('Xóa nhân viên thất bại')).toBeInTheDocument()
  })

  it('gỡ liên kết hỏi xác nhận rồi gọi unlink', async () => {
    renderPage()
    const row = await rowOf('Trần Thị Bình')
    await userEvent.click(within(row).getByRole('button', { name: 'Gỡ liên kết tài khoản' }))
    const confirm = await dialogNamed('Gỡ liên kết tài khoản?')
    expect(
      within(confirm).getByText('Tài khoản sẽ bị vô hiệu hóa, nhân viên không thể đăng nhập bằng tài khoản này.')
    ).toBeInTheDocument()
    await userEvent.click(within(confirm).getByRole('button', { name: 'Gỡ liên kết' }))
    await waitFor(() => expect(svc.unlink).toHaveBeenCalledWith(2))
    expect(await screen.findByText('Đã gỡ liên kết tài khoản của Trần Thị Bình')).toBeInTheDocument()
  })
})

describe('liên kết tài khoản', () => {
  it('đoán vai trò theo phòng ban, bắt chọn ít nhất một vai trò, gửi đúng mảng', async () => {
    renderPage()
    const row = await rowOf('Nguyễn Văn An')
    await userEvent.click(within(row).getByRole('button', { name: 'Liên kết tài khoản' }))
    const dialog = await dialogNamed('Liên kết tài khoản hệ thống')
    expect(within(dialog).getByText('Tên đăng nhập: NV001')).toBeInTheDocument()
    expect(within(dialog).getByText('NV001 · Kế toán')).toBeInTheDocument()
    // Phòng Kế toán → đoán vai trò Kế toán
    const accountant = within(dialog).getByRole('checkbox', { name: 'Kế toán' })
    expect(accountant).toBeChecked()

    await userEvent.click(accountant)
    await userEvent.click(within(dialog).getByRole('button', { name: 'Liên kết tài khoản' }))
    expect(await within(dialog).findByText('Chọn ít nhất một vai trò')).toBeInTheDocument()
    expect(svc.linkUser).not.toHaveBeenCalled()

    await userEvent.click(within(dialog).getByRole('checkbox', { name: 'Nhân sự' }))
    await userEvent.click(within(dialog).getByRole('checkbox', { name: 'Kế toán' }))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Liên kết tài khoản' }))
    await waitFor(() => expect(svc.linkUser).toHaveBeenCalledWith(1, ['HR_STAFF', 'ACCOUNTANT']))
    expect(
      await screen.findByText('Đã liên kết tài khoản cho Nguyễn Văn An và gửi thông tin đăng nhập tới an@congty.vn')
    ).toBeInTheDocument()
    await waitFor(() =>
      expect(screen.queryByRole('dialog', { name: 'Liên kết tài khoản hệ thống' })).not.toBeInTheDocument()
    )
  })

  it('lỗi liên kết hiện câu của backend', async () => {
    svc.linkUser.mockImplementationOnce(() => apiError('Email đã được dùng'))
    renderPage()
    const row = await rowOf('Nguyễn Văn An')
    await userEvent.click(within(row).getByRole('button', { name: 'Liên kết tài khoản' }))
    const dialog = await dialogNamed('Liên kết tài khoản hệ thống')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Liên kết tài khoản' }))
    expect(await screen.findByText('Email đã được dùng')).toBeInTheDocument()
    expect(screen.getByRole('dialog', { name: 'Liên kết tài khoản hệ thống' })).toBeInTheDocument()
  })
})
