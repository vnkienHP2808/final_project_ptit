// Nhãn có dấu * bắt buộc (aria-hidden) nên tìm ô theo phần đầu của nhãn
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import dayjs from 'dayjs'
import { ToastProvider } from '@/shared/design-system'
import type { CreateTaxPolicyRequest, TaxPolicy } from '@/shared/types/tax-policy.type'
import TaxPolicyFormModal from './components/tax-policy-form-modal'

const today = dayjs().format('YYYY-MM-DD')

const policy: TaxPolicy = {
  id: 5,
  name: 'Biểu thuế 2026',
  effectiveFrom: '2026-07-01',
  effectiveTo: null,
  description: 'Luật 109/2025/QH15',
  // Cố ý xếp lộn: form phải sắp theo bracketOrder
  brackets: [
    { id: 2, bracketOrder: 2, lowerBound: 10000000, upperBound: null, rate: 0.1 },
    { id: 1, bracketOrder: 1, lowerBound: 0, upperBound: 10000000, rate: 0.05 }
  ]
}

const renderForm = (value: TaxPolicy | null = null) => {
  const onSubmit = vi.fn<(payload: CreateTaxPolicyRequest, id?: number) => Promise<boolean>>(() =>
    Promise.resolve(true)
  )
  const onCancel = vi.fn()
  render(
    <ToastProvider>
      <TaxPolicyFormModal open policy={value} onCancel={onCancel} onSubmit={onSubmit} />
    </ToastProvider>
  )
  return { onSubmit, onCancel }
}

const bracket = (index: number) => screen.getByRole('group', { name: `Bậc ${index}` })
const lowerInput = (index: number) => within(bracket(index)).getByLabelText(/^Thu nhập tính thuế từ/)
const upperInput = (index: number) => within(bracket(index)).getByLabelText(/^Thu nhập tính thuế đến/)
const rateInput = (index: number) => within(bracket(index)).getByLabelText(/^Thuế suất/)
const createButton = () => screen.getByRole('button', { name: 'Tạo biểu thuế' })

beforeEach(() => vi.clearAllMocks())

describe('create tax policy', () => {
  it('starts with one bracket from 0 at 5% and requires a name', async () => {
    const { onSubmit } = renderForm()
    expect(lowerInput(1)).toHaveValue('0')
    expect(upperInput(1)).toHaveValue('')
    expect(rateInput(1)).toHaveValue('5')
    expect(screen.getByLabelText(/^Hiệu lực từ/)).toHaveValue(dayjs().format('DD/MM/YYYY'))
    expect(within(bracket(1)).getByRole('button', { name: 'Xóa bậc 1' })).toBeDisabled()

    await userEvent.click(createButton())
    expect(await screen.findByText('Nhập tên biểu thuế')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('sends rates as fractions, dates as YYYY-MM-DD and no description when blank', async () => {
    const { onSubmit, onCancel } = renderForm()
    await userEvent.type(screen.getByLabelText(/^Tên biểu thuế/), '  Biểu mới  ')
    await userEvent.type(upperInput(1), '10000000')
    await userEvent.tab()
    expect(upperInput(1)).toHaveValue('10.000.000')

    await userEvent.click(screen.getByRole('button', { name: 'Thêm bậc thuế' }))
    // Bậc mới bắt đầu đúng bằng mức kết thúc của bậc trước
    expect(lowerInput(2)).toHaveValue('10.000.000')
    expect(rateInput(2)).toHaveValue('5')
    await userEvent.clear(rateInput(2))
    await userEvent.type(rateInput(2), '12,5')

    await userEvent.click(createButton())
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    expect(onSubmit).toHaveBeenCalledWith(
      {
        name: 'Biểu mới',
        effectiveFrom: today,
        effectiveTo: null,
        description: undefined,
        brackets: [
          { lowerBound: 0, upperBound: 10000000, rate: 0.05 },
          { lowerBound: 10000000, upperBound: null, rate: 0.125 }
        ]
      },
      undefined
    )
    await waitFor(() => expect(onCancel).toHaveBeenCalled())
  })

  it('reports bracket rules with the old messages', async () => {
    const { onSubmit } = renderForm()
    await userEvent.type(screen.getByLabelText(/^Tên biểu thuế/), 'Biểu mới')
    await userEvent.click(screen.getByRole('button', { name: 'Thêm bậc thuế' }))
    await userEvent.click(createButton())
    expect(await screen.findByText('Bậc 1: chỉ bậc cuối cùng được để trống giới hạn trên')).toBeInTheDocument()

    await userEvent.click(within(bracket(2)).getByRole('button', { name: 'Xóa bậc 2' }))
    await userEvent.clear(rateInput(1))
    await userEvent.type(rateInput(1), '120')
    await userEvent.click(createButton())
    expect(await screen.findByText('Bậc 1: thuế suất phải nằm trong khoảng 0–100%')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('requires the lower bound and the rate of every bracket', async () => {
    const { onSubmit } = renderForm()
    await userEvent.type(screen.getByLabelText(/^Tên biểu thuế/), 'Biểu mới')
    await userEvent.clear(lowerInput(1))
    await userEvent.clear(rateInput(1))
    await userEvent.click(createButton())
    expect(await screen.findByText('Nhập mức bắt đầu')).toBeInTheDocument()
    expect(screen.getByText('Nhập thuế suất')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('blocks saving when a bracket number is typed wrongly', async () => {
    const { onSubmit } = renderForm()
    await userEvent.type(screen.getByLabelText(/^Tên biểu thuế/), 'Biểu mới')
    await userEvent.type(upperInput(1), 'mười triệu')
    await userEvent.click(createButton())
    expect(await screen.findByText('Giá trị không hợp lệ')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('rejects an end date before the start date', async () => {
    const { onSubmit } = renderForm()
    await userEvent.type(screen.getByLabelText(/^Tên biểu thuế/), 'Biểu mới')
    await userEvent.type(screen.getByLabelText(/^Hiệu lực đến/), '01/01/2000')
    await userEvent.click(createButton())
    expect(await screen.findByText('Phải sau ngày bắt đầu')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('requires the start date', async () => {
    const { onSubmit } = renderForm()
    await userEvent.type(screen.getByLabelText(/^Tên biểu thuế/), 'Biểu mới')
    await userEvent.clear(screen.getByLabelText(/^Hiệu lực từ/))
    await userEvent.click(createButton())
    expect(await screen.findByText('Chọn ngày bắt đầu')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })
})

describe('edit tax policy', () => {
  it('fills brackets in order with percent rates and sends the update with the id', async () => {
    const { onSubmit } = renderForm(policy)
    expect(screen.getByLabelText(/^Tên biểu thuế/)).toHaveValue('Biểu thuế 2026')
    expect(screen.getByLabelText(/^Hiệu lực từ/)).toHaveValue('01/07/2026')
    expect(screen.getByLabelText(/^Mô tả/)).toHaveValue('Luật 109/2025/QH15')
    expect(lowerInput(1)).toHaveValue('0')
    expect(upperInput(1)).toHaveValue('10.000.000')
    expect(rateInput(1)).toHaveValue('5')
    expect(lowerInput(2)).toHaveValue('10.000.000')
    expect(rateInput(2)).toHaveValue('10')

    await userEvent.type(screen.getByLabelText(/^Hiệu lực đến/), '30/06/2027')
    await userEvent.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    expect(onSubmit).toHaveBeenCalledWith(
      {
        name: 'Biểu thuế 2026',
        effectiveFrom: '2026-07-01',
        effectiveTo: '2027-06-30',
        description: 'Luật 109/2025/QH15',
        brackets: [
          { lowerBound: 0, upperBound: 10000000, rate: 0.05 },
          { lowerBound: 10000000, upperBound: null, rate: 0.1 }
        ]
      },
      5
    )
  })
})
