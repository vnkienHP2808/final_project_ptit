// Test trang Doanh nghiệp: mock companyService, bọc ToastProvider giống Root.tsx
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ToastProvider } from '@/shared/design-system'
import type { Company } from '@/shared/types/company.type'
import CompanyPage from './index'

const svc = vi.hoisted(() => ({ get: vi.fn(), update: vi.fn(), updateBankAccount: vi.fn(), updateTaxProfile: vi.fn() }))

vi.mock('@/shared/services/company.service', () => ({
  default: {
    get: svc.get,
    update: svc.update,
    updateBankAccount: svc.updateBankAccount,
    updateTaxProfile: svc.updateTaxProfile
  }
}))

const COMPANY: Company = {
  id: 7,
  name: 'Cửa hàng SmallBiz',
  taxCode: '0312345678',
  address: '12 Nguyễn Văn Cừ',
  phone: '0901234567',
  email: 'lienhe@smallbiz.vn',
  bankBin: '970422',
  bankAccountNo: '190006123456',
  bankAccountName: 'CONG TY SMALLBIZ',
  bankConfigured: true
}

const UNCONFIGURED: Company = {
  ...COMPANY,
  bankBin: null,
  bankAccountNo: null,
  bankAccountName: null,
  bankConfigured: false
}

const ok = (data: Company, message = 'Cập nhật thành công') => ({ data: { data, message } })

const renderPage = () =>
  render(
    <ToastProvider>
      <CompanyPage />
    </ToastProvider>
  )

const loadPage = async (company: Company = COMPANY) => {
  svc.get.mockResolvedValue(ok(company))
  renderPage()
  await screen.findByRole('heading', { name: 'Hồ sơ doanh nghiệp' })
}

// Card là <section> có tiêu đề <h2>: tìm thẻ qua tiêu đề
const cardOf = (title: string) => {
  const section = screen.getByRole('heading', { name: title }).closest('section')
  if (!section) throw new Error(`Không thấy thẻ ${title}`)
  return section
}
const infoCard = () => cardOf('Thông tin doanh nghiệp')
const bankCard = () => cardOf('Tài khoản nhận chuyển khoản')

beforeEach(() => {
  vi.clearAllMocks()
})

describe('tải hồ sơ', () => {
  it('shows skeletons while loading, then the form filled with company data', async () => {
    let finish!: (value: unknown) => void
    svc.get.mockReturnValue(new Promise((resolve) => (finish = resolve)))
    const { container } = renderPage()
    expect(container.querySelectorAll('.sb-skeleton').length).toBeGreaterThan(0)
    expect(screen.queryByLabelText(/Tên doanh nghiệp/)).not.toBeInTheDocument()

    finish(ok(COMPANY))
    expect(await screen.findByLabelText(/Tên doanh nghiệp/)).toHaveValue('Cửa hàng SmallBiz')
    expect(container.querySelector('.sb-skeleton')).toBeNull()
    expect(screen.getByLabelText(/Mã số thuế/)).toHaveValue('0312345678')
    expect(screen.getByLabelText(/Điện thoại/)).toHaveValue('0901234567')
    expect(screen.getByLabelText(/Email/)).toHaveValue('lienhe@smallbiz.vn')
    expect(screen.getByLabelText(/Địa chỉ/)).toHaveValue('12 Nguyễn Văn Cừ')
    expect(screen.getByRole('combobox', { name: 'Ngân hàng' })).toHaveValue('MB Bank • 970422')
    expect(screen.getByLabelText(/Số tài khoản/)).toHaveValue('190006123456')
    expect(screen.getByLabelText(/Tên chủ tài khoản/)).toHaveValue('CONG TY SMALLBIZ')
  })

  it('shows tags for tax code, completeness and configured bank', async () => {
    await loadPage()
    expect(within(infoCard()).getByText('MST: 0312345678')).toBeInTheDocument()
    expect(within(infoCard()).getByText('Đã cập nhật')).toBeInTheDocument()
    expect(within(bankCard()).getByText('MB Bank')).toBeInTheDocument()
    expect(within(bankCard()).getByText('Đã cấu hình')).toBeInTheDocument()
    expect(screen.queryByText('Chưa có tài khoản nhận chuyển khoản')).not.toBeInTheDocument()
  })

  it('warns when the bank account is not configured', async () => {
    await loadPage(UNCONFIGURED)
    expect(within(bankCard()).getByText('Chưa cấu hình')).toBeInTheDocument()
    expect(screen.getByText('Chưa có tài khoản nhận chuyển khoản')).toBeInTheDocument()
    expect(
      screen.getByText('Điền thông tin bên dưới để có thể tạo mã VietQR khi khách thanh toán bằng chuyển khoản.')
    ).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: 'Ngân hàng' })).toHaveValue('')
  })

  it('shows the load error and retries', async () => {
    svc.get.mockRejectedValueOnce(new Error('network')).mockResolvedValueOnce(ok(COMPANY))
    renderPage()
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Không tải được hồ sơ doanh nghiệp')
    expect(alert).toHaveTextContent('Có lỗi xảy ra. Vui lòng thử lại.')
    await userEvent.click(within(alert).getByRole('button', { name: 'Thử lại' }))
    expect(await screen.findByLabelText(/Tên doanh nghiệp/)).toHaveValue('Cửa hàng SmallBiz')
    expect(svc.get).toHaveBeenCalledTimes(2)
  })

  it('reloads from the header button', async () => {
    await loadPage()
    await userEvent.click(screen.getByRole('button', { name: 'Tải lại' }))
    await screen.findByLabelText(/Tên doanh nghiệp/)
    expect(svc.get).toHaveBeenCalledTimes(2)
  })
})

describe('thông tin doanh nghiệp', () => {
  it('keeps the save button disabled until something changes', async () => {
    await loadPage()
    expect(within(infoCard()).getByRole('button', { name: 'Lưu thông tin' })).toBeDisabled()
    expect(within(infoCard()).getByRole('button', { name: 'Hoàn tác' })).toBeDisabled()
  })

  it('shows the existing validation messages and does not save', async () => {
    await loadPage()
    await userEvent.clear(screen.getByLabelText(/Tên doanh nghiệp/))
    await userEvent.type(screen.getByLabelText(/Tên doanh nghiệp/), '   ')
    await userEvent.clear(screen.getByLabelText(/Mã số thuế/))
    await userEvent.type(screen.getByLabelText(/Mã số thuế/), '12345')
    await userEvent.clear(screen.getByLabelText(/Điện thoại/))
    await userEvent.type(screen.getByLabelText(/Điện thoại/), '12ab')
    await userEvent.clear(screen.getByLabelText(/Email/))
    await userEvent.type(screen.getByLabelText(/Email/), 'sai-email')
    await userEvent.click(screen.getByRole('button', { name: 'Lưu thông tin' }))

    expect(await screen.findByText('Vui lòng nhập tên doanh nghiệp')).toBeInTheDocument()
    expect(screen.getByText('Mã số thuế gồm 10 chữ số, hoặc 10 chữ số - 3 chữ số')).toBeInTheDocument()
    expect(screen.getByText('Số điện thoại không hợp lệ')).toBeInTheDocument()
    expect(screen.getByText('Email không hợp lệ')).toBeInTheDocument()
    expect(screen.getByLabelText(/Tên doanh nghiệp/)).toHaveAttribute('aria-invalid', 'true')
    expect(svc.update).not.toHaveBeenCalled()
  })

  it('requires a tax code', async () => {
    await loadPage()
    await userEvent.clear(screen.getByLabelText(/Mã số thuế/))
    await userEvent.click(screen.getByRole('button', { name: 'Lưu thông tin' }))
    expect(await screen.findByText('Vui lòng nhập mã số thuế')).toBeInTheDocument()
    expect(svc.update).not.toHaveBeenCalled()
  })

  it('saves trimmed values and sends null for empty optional fields', async () => {
    await loadPage()
    svc.update.mockResolvedValue(
      ok({ ...COMPANY, name: 'SmallBiz Mới', taxCode: '0312345678-001', address: null, phone: null, email: null })
    )
    const name = screen.getByLabelText(/Tên doanh nghiệp/)
    await userEvent.clear(name)
    await userEvent.type(name, '  SmallBiz Mới  ')
    await userEvent.clear(screen.getByLabelText(/Mã số thuế/))
    await userEvent.type(screen.getByLabelText(/Mã số thuế/), '0312345678-001')
    await userEvent.clear(screen.getByLabelText(/Điện thoại/))
    await userEvent.clear(screen.getByLabelText(/Email/))
    await userEvent.clear(screen.getByLabelText(/Địa chỉ/))
    await userEvent.type(screen.getByLabelText(/Địa chỉ/), '   ')
    await userEvent.click(screen.getByRole('button', { name: 'Lưu thông tin' }))

    await waitFor(() =>
      expect(svc.update).toHaveBeenCalledWith(7, {
        name: 'SmallBiz Mới',
        taxCode: '0312345678-001',
        address: null,
        phone: null,
        email: null
      })
    )
    expect(await screen.findByText('Cập nhật thành công')).toBeInTheDocument()
    expect(screen.getByLabelText(/Tên doanh nghiệp/)).toHaveValue('SmallBiz Mới')
    await waitFor(() => expect(screen.getByRole('button', { name: 'Lưu thông tin' })).toBeDisabled())
  })

  it('shows the error and keeps the edits when saving fails', async () => {
    await loadPage()
    svc.update.mockRejectedValue(new Error('boom'))
    const name = screen.getByLabelText(/Tên doanh nghiệp/)
    await userEvent.clear(name)
    await userEvent.type(name, 'Tên mới')
    await userEvent.click(screen.getByRole('button', { name: 'Lưu thông tin' }))
    expect(await screen.findByText('Có lỗi xảy ra. Vui lòng thử lại.')).toBeInTheDocument()
    expect(name).toHaveValue('Tên mới')
    expect(screen.getByRole('button', { name: 'Lưu thông tin' })).toBeEnabled()
  })

  it('reverts edits with Hoàn tác', async () => {
    await loadPage()
    const name = screen.getByLabelText(/Tên doanh nghiệp/)
    await userEvent.clear(name)
    await userEvent.type(name, 'Tên tạm')
    await userEvent.click(within(infoCard()).getByRole('button', { name: 'Hoàn tác' }))
    expect(name).toHaveValue('Cửa hàng SmallBiz')
    expect(within(infoCard()).getByRole('button', { name: 'Lưu thông tin' })).toBeDisabled()
  })
})

describe('tài khoản ngân hàng', () => {
  const bank = () => screen.getByRole('combobox', { name: 'Ngân hàng' })

  it('saves the BIN of a suggestion picked from the list', async () => {
    await loadPage(UNCONFIGURED)
    svc.updateBankAccount.mockResolvedValue(ok(COMPANY, 'Đã lưu tài khoản'))
    await userEvent.type(bank(), 'vietcom')
    await userEvent.click(await screen.findByRole('option', { name: 'Vietcombank • 970436' }))
    expect(bank()).toHaveValue('Vietcombank • 970436')
    await userEvent.type(screen.getByLabelText(/Số tài khoản/), '0011-0022 33')
    expect(screen.getByLabelText(/Số tài khoản/)).toHaveValue('0011002233')
    await userEvent.type(screen.getByLabelText(/Tên chủ tài khoản/), '  NGUYEN VAN A  ')
    await userEvent.click(screen.getByRole('button', { name: 'Lưu tài khoản' }))

    await waitFor(() =>
      expect(svc.updateBankAccount).toHaveBeenCalledWith(7, {
        bankBin: '970436',
        accountNo: '0011002233',
        accountName: 'NGUYEN VAN A'
      })
    )
    expect(await screen.findByText('Đã lưu tài khoản')).toBeInTheDocument()
  })

  it('keeps a typed BIN that is not in the suggestions and saves it as typed', async () => {
    await loadPage()
    svc.updateBankAccount.mockResolvedValue(ok({ ...COMPANY, bankBin: '970999' }))
    await userEvent.clear(bank())
    await userEvent.type(bank(), '970999')
    await userEvent.tab()
    expect(bank()).toHaveValue('970999')
    await userEvent.click(screen.getByRole('button', { name: 'Lưu tài khoản' }))

    await waitFor(() =>
      expect(svc.updateBankAccount).toHaveBeenCalledWith(7, {
        bankBin: '970999',
        accountNo: '190006123456',
        accountName: 'CONG TY SMALLBIZ'
      })
    )
  })

  it('stores only the 6-digit BIN found inside typed text', async () => {
    await loadPage()
    svc.updateBankAccount.mockResolvedValue(ok({ ...COMPANY, bankBin: '970415' }))
    await userEvent.clear(bank())
    await userEvent.type(bank(), 'ngân hàng 970415')
    await userEvent.tab()
    // Mã BIN khớp ngân hàng trong danh sách thì ô hiện tên ngân hàng như trước
    expect(bank()).toHaveValue('VietinBank • 970415')
    await userEvent.click(screen.getByRole('button', { name: 'Lưu tài khoản' }))
    await waitFor(() =>
      expect(svc.updateBankAccount).toHaveBeenCalledWith(7, expect.objectContaining({ bankBin: '970415' }))
    )
  })

  it('keeps free text that is not a BIN and reports the existing error', async () => {
    await loadPage()
    await userEvent.clear(bank())
    await userEvent.type(bank(), 'Ngân hàng lạ')
    await userEvent.tab()
    expect(bank()).toHaveValue('Ngân hàng lạ')
    await userEvent.click(screen.getByRole('button', { name: 'Lưu tài khoản' }))
    expect(await screen.findByText('Mã BIN phải gồm đúng 6 chữ số')).toBeInTheDocument()
    expect(bank()).toHaveAttribute('aria-invalid', 'true')
    expect(svc.updateBankAccount).not.toHaveBeenCalled()
  })

  it('shows the existing required messages when the account is empty', async () => {
    await loadPage(UNCONFIGURED)
    await userEvent.type(screen.getByLabelText(/Tên chủ tài khoản/), ' ')
    await userEvent.click(screen.getByRole('button', { name: 'Lưu tài khoản' }))
    expect(await screen.findByText('Vui lòng chọn ngân hàng hoặc nhập mã BIN')).toBeInTheDocument()
    expect(screen.getByText('Vui lòng nhập số tài khoản')).toBeInTheDocument()
    expect(screen.getByText('Vui lòng nhập tên chủ tài khoản')).toBeInTheDocument()
    expect(svc.updateBankAccount).not.toHaveBeenCalled()
  })

  it('rejects an account number that is too short', async () => {
    await loadPage()
    await userEvent.clear(screen.getByLabelText(/Số tài khoản/))
    await userEvent.type(screen.getByLabelText(/Số tài khoản/), '12345')
    await userEvent.click(screen.getByRole('button', { name: 'Lưu tài khoản' }))
    expect(await screen.findByText('Số tài khoản phải gồm 6–19 chữ số')).toBeInTheDocument()
    expect(svc.updateBankAccount).not.toHaveBeenCalled()
  })

  it('reverts the bank name with Hoàn tác', async () => {
    await loadPage()
    await userEvent.clear(bank())
    await userEvent.type(bank(), '970999')
    await userEvent.tab()
    await userEvent.click(within(bankCard()).getByRole('button', { name: 'Hoàn tác' }))
    expect(bank()).toHaveValue('MB Bank • 970422')
    expect(within(bankCard()).getByRole('button', { name: 'Lưu tài khoản' })).toBeDisabled()
  })
})

describe('thông tin thuế (hồ sơ dùng chung cho Trợ lý AI)', () => {
  const taxCard = () => cardOf('Thông tin thuế')

  it('shows the saved profile and saves the edits with the general fields', async () => {
    await loadPage({ ...COMPANY, businessType: 'UNKNOWN', vatMethod: 'DEDUCTION', mainIndustry: null })
    expect(within(taxCard()).getByText('Chưa khai đủ')).toBeInTheDocument()
    svc.updateTaxProfile.mockResolvedValue(
      ok({ ...COMPANY, businessType: 'SOLE_PROPRIETOR', vatMethod: 'DEDUCTION', mainIndustry: 'Bán lẻ' })
    )
    await userEvent.selectOptions(within(taxCard()).getByLabelText('Loại hình'), 'SOLE_PROPRIETOR')
    await userEvent.type(within(taxCard()).getByLabelText('Ngành nghề chính'), '  Bán lẻ ')
    await userEvent.click(within(taxCard()).getByRole('button', { name: 'Lưu thông tin thuế' }))

    await waitFor(() =>
      expect(svc.updateTaxProfile).toHaveBeenCalledWith(7, {
        businessType: 'SOLE_PROPRIETOR',
        vatMethod: 'DEDUCTION',
        mainIndustry: 'Bán lẻ'
      })
    )
    expect(await within(taxCard()).findByText('Đã khai')).toBeInTheDocument()
  })

  it('offers the three business types of REPORT_ERD 4.1', async () => {
    await loadPage()
    const options = within(within(taxCard()).getByLabelText('Loại hình')).getAllByRole('option')
    expect(options.map((o) => o.textContent)).toEqual([
      'Công ty TNHH, cổ phần',
      'Doanh nghiệp tư nhân',
      'Hộ, cá nhân kinh doanh',
      'Chưa khai'
    ])
  })
})
