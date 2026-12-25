import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import dayjs from 'dayjs'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { SalaryRule } from '@/shared/types/salary-rule.type'
import type { TaxPolicy } from '@/shared/types/tax-policy.type'
import SalaryRulesPage from './index'

const getList = vi.fn()
const getEffective = vi.fn()
const removeRule = vi.fn()
const getPolicies = vi.fn()
const getEffectivePolicy = vi.fn()
const removePolicy = vi.fn()

vi.mock('@/shared/services/salary-rule.service', () => ({
  default: {
    getList: () => getList(),
    getEffective: (date?: string) => getEffective(date),
    remove: (id: number) => removeRule(id),
    create: vi.fn(),
    update: vi.fn()
  }
}))
vi.mock('@/shared/services/tax-policy.service', () => ({
  default: {
    getList: () => getPolicies(),
    getEffective: (date?: string) => getEffectivePolicy(date),
    remove: (id: number) => removePolicy(id),
    create: vi.fn(),
    update: vi.fn()
  }
}))

const rules: SalaryRule[] = [
  {
    id: 1,
    ruleType: 'MINIMUM_WAGE',
    ruleKey: 'MINIMUM_WAGE_I',
    label: 'Lương tối thiểu vùng I',
    ruleValue: 4960000,
    unit: 'VND',
    effectiveFrom: '2026-01-01',
    effectiveTo: null,
    description: 'Nghị định 74'
  },
  {
    id: 2,
    ruleType: 'INSURANCE',
    ruleKey: 'INSURANCE_BHTN_RATE',
    label: 'Tỷ lệ NLĐ đóng BHTN',
    ruleValue: 0.01,
    unit: 'RATE',
    effectiveFrom: '2020-01-01',
    effectiveTo: '2021-12-31',
    description: null
  },
  {
    id: 3,
    ruleType: 'OVERTIME',
    ruleKey: 'OVERTIME_HOLIDAY_RATE',
    label: 'Hệ số làm thêm ngày lễ',
    ruleValue: 3,
    unit: 'MULTIPLIER',
    effectiveFrom: '2099-01-01',
    effectiveTo: null,
    description: null
  }
]

const policies: TaxPolicy[] = [
  {
    id: 9,
    name: 'Biểu thuế 5 bậc',
    effectiveFrom: '2026-07-01',
    effectiveTo: null,
    description: null,
    brackets: [
      { id: 1, bracketOrder: 1, lowerBound: 0, upperBound: 10000000, rate: 0.05 },
      { id: 2, bracketOrder: 2, lowerBound: 10000000, upperBound: null, rate: 0.35 }
    ]
  }
]

const ok = <T,>(data: T, message = 'OK') => Promise.resolve({ data: { data, message } })

let location = ''
const LocationProbe = () => {
  location = useLocation().search
  return null
}

const renderPage = (url = '/salary-rules') =>
  render(
    <MemoryRouter initialEntries={[url]}>
      <ToastProvider>
        <ConfirmProvider>
          <SalaryRulesPage />
          <LocationProbe />
        </ConfirmProvider>
      </ToastProvider>
    </MemoryRouter>
  )

beforeEach(() => {
  vi.clearAllMocks()
  getList.mockImplementation(() => ok(rules))
  getEffective.mockImplementation(() => ok([rules[0]]))
  getPolicies.mockImplementation(() => ok(policies))
  getEffectivePolicy.mockImplementation(() => ok(policies[0]))
})

it('lists rules with group, value, validity and status', async () => {
  renderPage()
  expect(screen.getByRole('heading', { name: 'Quy tắc tính lương' })).toBeInTheDocument()
  const row = (await screen.findByText('Lương tối thiểu vùng I')).closest('tr') as HTMLElement
  expect(within(row).getByText('Lương tối thiểu vùng')).toBeInTheDocument()
  expect(within(row).getByText('4.960.000 đ')).toBeInTheDocument()
  expect(within(row).getByText('Không giới hạn')).toBeInTheDocument()
  expect(within(row).getByText('Đang hiệu lực')).toBeInTheDocument()
  const expired = screen.getByText('Tỷ lệ NLĐ đóng BHTN').closest('tr') as HTMLElement
  expect(within(expired).getByText('1%')).toBeInTheDocument()
  expect(within(expired).getByText('Đã hết hiệu lực')).toBeInTheDocument()
  expect(screen.getByText('1–3 trong 3 quy tắc')).toBeInTheDocument()
})

it('filters by "only active" switch and by rule group', async () => {
  renderPage()
  await screen.findByText('Lương tối thiểu vùng I')
  await userEvent.click(screen.getByRole('switch', { name: 'Chỉ đang hiệu lực' }))
  expect(screen.queryByText('Tỷ lệ NLĐ đóng BHTN')).not.toBeInTheDocument()
  expect(screen.queryByText('Hệ số làm thêm ngày lễ')).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('switch', { name: 'Chỉ đang hiệu lực' }))

  await userEvent.click(screen.getByRole('button', { name: /^Làm thêm giờ/ }))
  expect(screen.getByRole('button', { name: /^Làm thêm giờ/ })).toHaveAttribute('aria-pressed', 'true')
  expect(screen.getByText('Hệ số làm thêm ngày lễ')).toBeInTheDocument()
  expect(screen.queryByText('Lương tối thiểu vùng I')).not.toBeInTheDocument()

  await userEvent.type(screen.getByPlaceholderText('Tìm theo tên, mã hoặc mô tả...'), 'không có')
  expect(await screen.findByText('Không có quy tắc nào phù hợp')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Thêm quy tắc mới' })).toBeInTheDocument()
})

it('shows the load error with a retry button', async () => {
  getList.mockImplementationOnce(() => Promise.reject(new Error('Mất kết nối')))
  renderPage()
  expect(await screen.findByText('Không tải được danh sách quy tắc')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
  expect(await screen.findByText('Lương tối thiểu vùng I')).toBeInTheDocument()
  expect(getList).toHaveBeenCalledTimes(2)
})

it('asks before deleting a rule with the old question', async () => {
  removeRule.mockImplementation(() => ok(null, 'Đã xóa quy tắc'))
  renderPage()
  await screen.findByText('Lương tối thiểu vùng I')
  await userEvent.click(screen.getByRole('button', { name: 'Xóa quy tắc Lương tối thiểu vùng I' }))
  const dialog = await screen.findByRole('dialog', { name: 'Xóa quy tắc "Lương tối thiểu vùng I"?' })
  expect(
    within(dialog).getByText(
      'Quy tắc chưa hiệu lực hoặc đã hết hiệu lực sẽ bị xóa vĩnh viễn. Quy tắc đang hiệu lực sẽ được đóng đến hết hôm qua để không làm sai lệch bảng lương đã tính.'
    )
  ).toBeInTheDocument()
  await userEvent.click(within(dialog).getByRole('button', { name: 'Hủy' }))
  expect(removeRule).not.toHaveBeenCalled()

  await userEvent.click(screen.getByRole('button', { name: 'Xóa quy tắc Lương tối thiểu vùng I' }))
  await userEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Xóa' }))
  await waitFor(() => expect(removeRule).toHaveBeenCalledWith(1))
  expect(await screen.findByText('Đã xóa quy tắc')).toBeInTheDocument()
  await waitFor(() => expect(getList).toHaveBeenCalledTimes(2))
})

it('opens the edit form with the chosen rule', async () => {
  renderPage()
  await screen.findByText('Lương tối thiểu vùng I')
  await userEvent.click(screen.getByRole('button', { name: 'Sửa quy tắc Lương tối thiểu vùng I' }))
  const dialog = await screen.findByRole('dialog', { name: 'Cập nhật quy tắc' })
  expect(within(dialog).getByLabelText(/^Giá trị/)).toHaveValue('4.960.000')
})

it('opens the effective rules panel for today and closes it with Escape', async () => {
  renderPage()
  await screen.findByText('Lương tối thiểu vùng I')
  await userEvent.click(screen.getByRole('button', { name: 'Bản đang áp dụng' }))
  const panel = await screen.findByRole('dialog', { name: 'Quy tắc đang áp dụng' })
  const today = dayjs().format('YYYY-MM-DD')
  await waitFor(() => expect(getEffective).toHaveBeenCalledWith(today))
  expect(getEffectivePolicy).toHaveBeenCalledWith(today)
  expect(await within(panel).findByText('Có 1 quy tắc đang hiệu lực')).toBeInTheDocument()
  expect(within(panel).getByText('Biểu thuế 5 bậc')).toBeInTheDocument()
  expect(within(panel).getByText('2 bậc')).toBeInTheDocument()
  expect(within(panel).getByText('4.960.000 đ')).toBeInTheDocument()

  const dateInput = within(panel).getByLabelText('Chọn ngày tính lương')
  await userEvent.clear(dateInput)
  await userEvent.type(dateInput, '15/01/2026{Enter}')
  await waitFor(() => expect(getEffective).toHaveBeenCalledWith('2026-01-15'))

  await userEvent.keyboard('{Escape}')
  await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Quy tắc đang áp dụng' })).not.toBeInTheDocument())
})

it('switches to the tax policy tab and keeps it in the URL', async () => {
  renderPage()
  await screen.findByText('Lương tối thiểu vùng I')
  expect(getPolicies).not.toHaveBeenCalled()
  await userEvent.click(screen.getByRole('tab', { name: 'Biểu thuế TNCN' }))
  expect(location).toBe('?tab=tax-policies')
  expect(await screen.findByText('Biểu thuế 5 bậc')).toBeInTheDocument()
  expect(screen.getByText('35%')).toBeInTheDocument()
  expect(screen.getByText('2 bậc thuế')).toBeInTheDocument()
})

it('opens the tax policy tab from the URL and asks before deleting a policy', async () => {
  removePolicy.mockImplementation(() => ok(null, 'Đã xóa biểu thuế'))
  renderPage('/salary-rules?tab=tax-policies')
  expect(await screen.findByText('Biểu thuế 5 bậc')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Xóa biểu thuế' }))
  const dialog = await screen.findByRole('dialog', { name: 'Xóa biểu thuế "Biểu thuế 5 bậc"?' })
  await userEvent.click(within(dialog).getByRole('button', { name: 'Xóa' }))
  await waitFor(() => expect(removePolicy).toHaveBeenCalledWith(9))
  expect(await screen.findByText('Đã xóa biểu thuế')).toBeInTheDocument()
})

it('shows the empty tax policy state', async () => {
  getPolicies.mockImplementation(() => ok([]))
  renderPage('/salary-rules?tab=tax-policies')
  expect(await screen.findByText('Chưa có biểu thuế nào')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Thêm biểu thuế đầu tiên' }))
  expect(await screen.findByRole('dialog', { name: 'Thêm biểu thuế TNCN' })).toBeInTheDocument()
})
