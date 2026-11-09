import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import dayjs, { type Dayjs } from 'dayjs'
import { useState } from 'react'
import { MoneyInput, NumberInput, DatePicker, DateRangePicker } from '@/shared/design-system'

it('MoneyInput reports numbers and reformats on blur', async () => {
  const change = vi.fn()
  render(<MoneyInput value={null} onChange={change} aria-label='Giá' />)
  const input = screen.getByLabelText('Giá')
  await userEvent.type(input, '1250000')
  expect(change).toHaveBeenLastCalledWith(1250000)
  await userEvent.tab()
  expect(input).toHaveValue('1.250.000')
  expect(input).not.toHaveAttribute('aria-invalid')
})

it('MoneyInput shows an existing value and flags bad or negative input without throwing', async () => {
  const change = vi.fn()
  render(<MoneyInput value={86400} onChange={change} aria-label='Giá' />)
  const input = screen.getByLabelText('Giá')
  expect(input).toHaveValue('86.400')
  await userEvent.clear(input)
  expect(change).toHaveBeenLastCalledWith(null)
  await userEvent.type(input, 'abc')
  await userEvent.tab()
  expect(input).toHaveAttribute('aria-invalid', 'true')
  expect(change).toHaveBeenLastCalledWith(null)
  await userEvent.clear(input)
  await userEvent.type(input, '-5000')
  await userEvent.tab()
  expect(input).toHaveAttribute('aria-invalid', 'true')
})

it('NumberInput follows a value changed from outside', () => {
  const Wrapper = () => {
    const [v, setV] = useState<number | null>(5)
    return (
      <>
        <NumberInput value={v} onChange={setV} decimals={1} aria-label='Số lượng' />
        <button onClick={() => setV(12.5)}>đặt</button>
      </>
    )
  }
  render(<Wrapper />)
  expect(screen.getByLabelText('Số lượng')).toHaveValue('5')
  screen.getByText('đặt').click()
  return screen.findByDisplayValue('12,5')
})

it('DatePicker accepts typed DD/MM/YYYY and respects minDate', async () => {
  const change = vi.fn()
  render(<DatePicker value={null} onChange={change} minDate={dayjs('2026-11-01')} />)
  const input = screen.getByPlaceholderText('DD/MM/YYYY')
  await userEvent.type(input, '05/11/2026')
  await userEvent.tab()
  expect(change.mock.lastCall?.[0]?.format('DD/MM/YYYY')).toBe('05/11/2026')
  expect(input).not.toHaveAttribute('aria-invalid')
  await userEvent.clear(input)
  await userEvent.type(input, '20/10/2026')
  await userEvent.tab()
  expect(input).toHaveAttribute('aria-invalid', 'true')
  expect(change).toHaveBeenLastCalledWith(null)
  await userEvent.clear(input)
  await userEvent.type(input, '31/02/2026')
  await userEvent.tab()
  expect(input).toHaveAttribute('aria-invalid', 'true')
})

it('DatePicker calendar picks a day', async () => {
  const Wrapper = () => {
    const [v, setV] = useState<Dayjs | null>(dayjs('2026-11-05'))
    return <DatePicker value={v} onChange={setV} />
  }
  render(<Wrapper />)
  await userEvent.click(screen.getByRole('button', { name: 'Chọn ngày' }))
  const day = screen.getByRole('button', { name: /12.*11.*2026|ngày 12/i })
  await userEvent.click(day)
  expect(screen.getByPlaceholderText('DD/MM/YYYY')).toHaveValue('12/11/2026')
})

it('DatePicker moves to the next month and back without changing the selected day', async () => {
  const change = vi.fn()
  render(<DatePicker value={dayjs('2026-11-05')} onChange={change} />)
  await userEvent.click(screen.getByRole('button', { name: 'Chọn ngày' }))
  await userEvent.click(screen.getByRole('button', { name: 'Đến tháng tiếp theo' }))
  expect(screen.getByRole('button', { name: /12.*12.*2026/ })).toBeInTheDocument()
  expect(change).not.toHaveBeenCalled()
  await userEvent.click(screen.getByRole('button', { name: 'Đến tháng trước' }))
  await userEvent.click(screen.getByRole('button', { name: /12.*11.*2026|ngày 12/i }))
  expect(change.mock.calls[0][0].format('YYYY-MM-DD')).toBe('2026-11-12')
})

it('DateRangePicker swaps a reversed range', async () => {
  const change = vi.fn()
  render(<DateRangePicker value={[null, null]} onChange={change} />)
  const [from, to] = screen.getAllByPlaceholderText('DD/MM/YYYY')
  await userEvent.type(from, '10/11/2026')
  await userEvent.type(to, '01/11/2026')
  await userEvent.tab()
  const [a, b] = change.mock.lastCall![0]
  expect(a.format('DD/MM/YYYY')).toBe('01/11/2026')
  expect(b.format('DD/MM/YYYY')).toBe('10/11/2026')
  expect(from).toHaveValue('01/11/2026')
  expect(to).toHaveValue('10/11/2026')
})

it('DateRangePicker has a separate one-month calendar for each field', async () => {
  const Wrapper = () => {
    const [v, setV] = useState<[Dayjs | null, Dayjs | null]>([dayjs('2026-11-01'), dayjs('2026-11-10')])
    return <DateRangePicker value={v} onChange={setV} />
  }
  render(<Wrapper />)
  const [from, to] = screen.getAllByPlaceholderText('DD/MM/YYYY')

  // Lịch của ô "Từ ngày" chỉ đổi ngày bắt đầu
  await userEvent.click(screen.getByRole('button', { name: 'Chọn ngày bắt đầu' }))
  await userEvent.click(screen.getByRole('button', { name: /(^|\D)5.*11.*2026|ngày 5 tháng 11/i }))
  expect(from).toHaveValue('05/11/2026')
  expect(to).toHaveValue('10/11/2026')
  // Chọn xong thì lịch đóng, không còn lịch nào mở
  expect(document.querySelector('.rdp-root')).not.toBeInTheDocument()

  // Lịch của ô "Đến ngày" chỉ đổi ngày kết thúc
  await userEvent.click(screen.getByRole('button', { name: 'Chọn ngày kết thúc' }))
  await userEvent.click(screen.getByRole('button', { name: /(^|\D)20.*11.*2026|ngày 20 tháng 11/i }))
  expect(from).toHaveValue('05/11/2026')
  expect(to).toHaveValue('20/11/2026')
})

it('DateRangePicker swaps when the calendar picks a start after the end', async () => {
  const Wrapper = () => {
    const [v, setV] = useState<[Dayjs | null, Dayjs | null]>([dayjs('2026-11-01'), dayjs('2026-11-10')])
    return <DateRangePicker value={v} onChange={setV} />
  }
  render(<Wrapper />)
  await userEvent.click(screen.getByRole('button', { name: 'Chọn ngày bắt đầu' }))
  await userEvent.click(screen.getByRole('button', { name: /(^|\D)25.*11.*2026|ngày 25 tháng 11/i }))
  const [from, to] = screen.getAllByPlaceholderText('DD/MM/YYYY')
  expect(from).toHaveValue('10/11/2026')
  expect(to).toHaveValue('25/11/2026')
})

it('DatePicker keeps the date when the already-selected day is clicked again', async () => {
  const Wrapper = () => {
    const [v, setV] = useState<Dayjs | null>(dayjs('2026-11-05'))
    return <DatePicker value={v} onChange={setV} />
  }
  render(<Wrapper />)
  await userEvent.click(screen.getByRole('button', { name: 'Chọn ngày' }))
  await userEvent.click(screen.getByRole('button', { name: /(^|\D)5.*11.*2026|ngày 5 tháng 11/i }))
  expect(screen.getByPlaceholderText('DD/MM/YYYY')).toHaveValue('05/11/2026')
})
