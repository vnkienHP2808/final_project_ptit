// Nhãn có dấu * bắt buộc (aria-hidden) nên tìm ô theo phần đầu của nhãn
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import dayjs from 'dayjs'
import { ToastProvider } from '@/shared/design-system'
import type { CreateSalaryRuleRequest, SalaryRule } from '@/shared/types/salary-rule.type'
import SalaryRuleFormModal from './components/salary-rule-form-modal'

const today = dayjs().format('YYYY-MM-DD')

const rateRule: SalaryRule = {
  id: 12,
  ruleType: 'INSURANCE',
  ruleKey: 'INSURANCE_BHXH_BHYT_RATE',
  label: 'Tỷ lệ NLĐ đóng BHXH + BHYT',
  ruleValue: 0.095,
  unit: 'RATE',
  effectiveFrom: '2026-01-01',
  effectiveTo: '2026-12-31',
  description: 'Theo Luật BHXH'
}

const vndRule: SalaryRule = {
  id: 3,
  ruleType: 'MINIMUM_WAGE',
  ruleKey: 'MINIMUM_WAGE_I',
  label: 'Lương tối thiểu vùng I',
  ruleValue: 4960000,
  unit: 'VND',
  effectiveFrom: '2026-01-01',
  effectiveTo: null,
  description: null
}

const renderForm = (rule: SalaryRule | null = null) => {
  const onSubmit = vi.fn<(payload: CreateSalaryRuleRequest, id?: number) => Promise<boolean>>(() =>
    Promise.resolve(true)
  )
  const onCancel = vi.fn()
  render(
    <ToastProvider>
      <SalaryRuleFormModal open rule={rule} onCancel={onCancel} onSubmit={onSubmit} />
    </ToastProvider>
  )
  return { onSubmit, onCancel }
}

const chooseKey = async (label: string) => {
  await userEvent.click(screen.getByRole('combobox', { name: 'Mã quy tắc' }))
  await userEvent.click(await screen.findByRole('option', { name: label }))
}

const valueInput = () => screen.getByLabelText(/^Giá trị/)
const createButton = () => screen.getByRole('button', { name: 'Tạo quy tắc' })

beforeEach(() => vi.clearAllMocks())

describe('create salary rule', () => {
  it('shows the existing required messages', async () => {
    const { onSubmit } = renderForm()
    await userEvent.click(createButton())
    expect(await screen.findByText('Vui lòng chọn mã quy tắc')).toBeInTheDocument()
    expect(screen.getByText('Vui lòng nhập giá trị cho quy tắc')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('sends a rate as a fraction with YYYY-MM-DD dates and a trimmed description', async () => {
    const { onSubmit, onCancel } = renderForm()
    await chooseKey('Tỷ lệ NLĐ đóng BHTN')
    expect(screen.getByText('Bảo hiểm')).toBeInTheDocument()
    await userEvent.type(valueInput(), '1,5')
    await userEvent.type(screen.getByLabelText(/^Kết thúc hiệu lực/), '31/12/2099')
    await userEvent.type(screen.getByLabelText(/^Mô tả/), '  Ghi chú  ')
    await userEvent.click(createButton())
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    expect(onSubmit).toHaveBeenCalledWith(
      {
        ruleKey: 'INSURANCE_BHTN_RATE',
        ruleValue: 0.015,
        effectiveFrom: today,
        effectiveTo: '2099-12-31',
        description: 'Ghi chú'
      },
      undefined
    )
    await waitFor(() => expect(onCancel).toHaveBeenCalled())
  })

  it('sends null effectiveTo and an empty description when left blank', async () => {
    const { onSubmit } = renderForm()
    await chooseKey('Lương tối thiểu vùng II')
    await userEvent.type(valueInput(), '4410000')
    await userEvent.click(createButton())
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    expect(onSubmit.mock.calls[0][0]).toEqual({
      ruleKey: 'MINIMUM_WAGE_II',
      ruleValue: 4410000,
      effectiveFrom: today,
      effectiveTo: null,
      description: ''
    })
  })

  it('keeps the unit rules and their messages', async () => {
    const { onSubmit } = renderForm()
    await chooseKey('Tỷ lệ NLĐ đóng BHTN')
    await userEvent.type(valueInput(), '150')
    await userEvent.click(createButton())
    expect(await screen.findByText('Tỷ lệ phải nằm trong khoảng 0–100%')).toBeInTheDocument()

    await chooseKey('Số giờ của một ngày công')
    await userEvent.type(valueInput(), '25')
    await userEvent.click(createButton())
    expect(await screen.findByText('Số giờ phải lớn hơn 0 và không quá 24')).toBeInTheDocument()

    await chooseKey('Hệ số làm thêm ngày lễ')
    await userEvent.type(valueInput(), '0')
    await userEvent.click(createButton())
    expect(await screen.findByText('Hệ số phải lớn hơn 0 và không quá 100')).toBeInTheDocument()

    await chooseKey('Số ngày nghỉ không lương thì tháng đó không đóng BH')
    await userEvent.type(valueInput(), '32')
    await userEvent.click(createButton())
    expect(await screen.findByText('Số ngày phải là số nguyên từ 0 đến 31')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('blocks saving when the value is typed wrongly instead of treating it as empty', async () => {
    const { onSubmit } = renderForm()
    await chooseKey('Lương tối thiểu vùng I')
    await userEvent.type(valueInput(), '12abc')
    await userEvent.click(createButton())
    expect(await screen.findByText('Giá trị không hợp lệ')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('clears the value when the rule key changes', async () => {
    renderForm()
    await chooseKey('Lương tối thiểu vùng I')
    await userEvent.type(valueInput(), '4960000')
    await userEvent.tab()
    expect(valueInput()).toHaveValue('4.960.000')
    await chooseKey('Tỷ lệ NLĐ đóng BHTN')
    expect(valueInput()).toHaveValue('')
  })

  it('rejects an end date before the start date with the old message', async () => {
    const { onSubmit } = renderForm()
    await chooseKey('Lương tối thiểu vùng I')
    await userEvent.type(valueInput(), '4960000')
    await userEvent.type(screen.getByLabelText(/^Kết thúc hiệu lực/), '01/01/2000')
    await userEvent.click(createButton())
    expect(await screen.findByText('Ngày kết thúc phải sau hoặc bằng ngày bắt đầu')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('does not save a wrongly typed end date as unlimited', async () => {
    const { onSubmit } = renderForm()
    await chooseKey('Lương tối thiểu vùng I')
    await userEvent.type(valueInput(), '4960000')
    await userEvent.type(screen.getByLabelText(/^Kết thúc hiệu lực/), '31/13/2099')
    await userEvent.click(createButton())
    expect(await screen.findByText('Ngày không hợp lệ, nhập theo dạng DD/MM/YYYY')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('requires the start date', async () => {
    const { onSubmit } = renderForm()
    await chooseKey('Lương tối thiểu vùng I')
    await userEvent.type(valueInput(), '4960000')
    await userEvent.clear(screen.getByLabelText(/^Bắt đầu hiệu lực/))
    await userEvent.click(createButton())
    expect(await screen.findByText('Vui lòng chọn ngày bắt đầu hiệu lực')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })
})

describe('edit salary rule', () => {
  it('fills the current values and sends the update with the rule id', async () => {
    const { onSubmit } = renderForm(rateRule)
    expect(screen.getByText('Quy tắc đang cập nhật')).toBeInTheDocument()
    expect(screen.getByText('Tỷ lệ NLĐ đóng BHXH + BHYT')).toBeInTheDocument()
    expect(screen.queryByRole('combobox', { name: 'Mã quy tắc' })).not.toBeInTheDocument()
    expect(valueInput()).toHaveValue('9,5')
    expect(screen.getByLabelText(/^Bắt đầu hiệu lực/)).toHaveValue('01/01/2026')
    expect(screen.getByLabelText(/^Kết thúc hiệu lực/)).toHaveValue('31/12/2026')
    expect(screen.getByLabelText(/^Mô tả/)).toHaveValue('Theo Luật BHXH')

    await userEvent.clear(valueInput())
    await userEvent.type(valueInput(), '10,5')
    await userEvent.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    expect(onSubmit).toHaveBeenCalledWith(
      {
        ruleKey: 'INSURANCE_BHXH_BHYT_RATE',
        ruleValue: 0.105,
        effectiveFrom: '2026-01-01',
        effectiveTo: '2026-12-31',
        description: 'Theo Luật BHXH'
      },
      12
    )
  })

  it('shows money values with thousand separators', () => {
    renderForm(vndRule)
    expect(valueInput()).toHaveValue('4.960.000')
    expect(screen.getByLabelText(/^Kết thúc hiệu lực/)).toHaveValue('')
  })
})
