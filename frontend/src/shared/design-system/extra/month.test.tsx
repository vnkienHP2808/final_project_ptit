import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import dayjs, { type Dayjs } from 'dayjs'
import { useState } from 'react'
import { Combobox, MonthPicker, formatVnMonth, parseVnMonth } from '@/shared/design-system'

describe('parseVnMonth / formatVnMonth', () => {
  it('reads MM/YYYY strictly as the first day of that month', () => {
    expect(parseVnMonth('11/2026')?.format('YYYY-MM-DD')).toBe('2026-11-01')
    expect(parseVnMonth(' 01/2027 ')?.format('YYYY-MM-DD')).toBe('2027-01-01')
    expect(parseVnMonth('13/2026')).toBeNull()
    expect(parseVnMonth('1/2026')).toBeNull()
    expect(parseVnMonth('2026-11')).toBeNull()
    expect(parseVnMonth('')).toBeNull()
    expect(formatVnMonth(dayjs('2026-11-15'))).toBe('11/2026')
    expect(formatVnMonth(null)).toBe('')
  })
})

describe('MonthPicker', () => {
  const Harness = ({ min, max }: { min?: Dayjs; max?: Dayjs }) => {
    const [v, setV] = useState<Dayjs | null>(dayjs('2026-11-01'))
    const [k, setK] = useState(0)
    return (
      <>
        <MonthPicker value={v} onChange={setV} minMonth={min} maxMonth={max} resetKey={k} aria-label='Tháng' />
        <span data-testid='value'>{v ? v.format('YYYY-MM-DD') : 'null'}</span>
        <button onClick={() => setK((x) => x + 1)}>Xóa lọc</button>
      </>
    )
  }

  it('accepts a typed month and flags an invalid one', async () => {
    render(<Harness />)
    const input = screen.getByLabelText('Tháng')
    expect(input).toHaveValue('11/2026')
    await userEvent.clear(input)
    await userEvent.type(input, '03/2026')
    await userEvent.tab()
    expect(screen.getByTestId('value')).toHaveTextContent('2026-03-01')
    await userEvent.clear(input)
    await userEvent.type(input, '13/2026')
    await userEvent.tab()
    expect(input).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByTestId('value')).toHaveTextContent('null')
    await userEvent.click(screen.getByText('Xóa lọc'))
    expect(input).toHaveValue('')
    expect(input).not.toHaveAttribute('aria-invalid')
  })

  it('picks a month from the grid and moves between years', async () => {
    render(<Harness />)
    await userEvent.click(screen.getByRole('button', { name: 'Chọn tháng' }))
    expect(screen.getByText('2026')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Năm trước' }))
    expect(screen.getByText('2025')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Tháng 7/2025' }))
    expect(screen.getByTestId('value')).toHaveTextContent('2025-07-01')
    expect(screen.getByLabelText('Tháng')).toHaveValue('07/2025')
  })

  it('disables months outside minMonth/maxMonth', async () => {
    render(<Harness min={dayjs('2026-03-01')} max={dayjs('2026-11-01')} />)
    await userEvent.click(screen.getByRole('button', { name: 'Chọn tháng' }))
    expect(screen.getByRole('button', { name: 'Tháng 2/2026' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Tháng 12/2026' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Tháng 6/2026' })).toBeEnabled()
  })
})

describe('Combobox freeText', () => {
  const banks = [
    { id: 1, name: 'Vietcombank' },
    { id: 2, name: 'Techcombank' }
  ]
  const Harness = () => {
    const [text, setText] = useState('')
    const [picked, setPicked] = useState<(typeof banks)[number] | null>(null)
    return (
      <>
        <Combobox
          freeText
          text={text}
          onTextChange={setText}
          value={picked}
          onChange={setPicked}
          options={banks}
          getLabel={(o) => o.name}
          getKey={(o) => o.id}
          placeholder='Ngân hàng'
        />
        <button>Sau</button>
        <span data-testid='text'>{text}</span>
      </>
    )
  }

  it('keeps text that is not in the suggestions', async () => {
    render(<Harness />)
    const input = screen.getByPlaceholderText('Ngân hàng')
    await userEvent.type(input, 'Ngân hàng Bản Việt')
    await userEvent.tab()
    expect(input).toHaveValue('Ngân hàng Bản Việt')
    expect(screen.getByTestId('text')).toHaveTextContent('Ngân hàng Bản Việt')
  })

  it('choosing a suggestion fills the text too', async () => {
    render(<Harness />)
    const input = screen.getByPlaceholderText('Ngân hàng')
    await userEvent.type(input, 'tech')
    await userEvent.click(screen.getByRole('option', { name: 'Techcombank' }))
    expect(input).toHaveValue('Techcombank')
    expect(screen.getByTestId('text')).toHaveTextContent('Techcombank')
  })
})

describe('date inputs report invalid text (onInvalidChange)', () => {
  it('DatePicker, DateRangePicker and MonthPicker tell empty apart from wrong', async () => {
    const { DatePicker, DateRangePicker } = await import('@/shared/design-system')
    const day = vi.fn()
    const range = vi.fn()
    const month = vi.fn()
    render(
      <>
        <DatePicker value={null} onChange={() => {}} onInvalidChange={day} aria-label='Ngày' />
        <DateRangePicker value={[null, null]} onChange={() => {}} onInvalidChange={range} />
        <MonthPicker value={null} onChange={() => {}} onInvalidChange={month} aria-label='Tháng' />
      </>
    )
    await userEvent.type(screen.getByLabelText('Ngày'), '31/02/2026')
    await userEvent.type(screen.getByLabelText('Từ ngày'), 'abc')
    await userEvent.type(screen.getByLabelText('Tháng'), '13/2026')
    await userEvent.tab()
    expect(day).toHaveBeenLastCalledWith('Ngày không hợp lệ, nhập theo dạng DD/MM/YYYY')
    expect(range).toHaveBeenLastCalledWith('Ngày không hợp lệ, nhập theo dạng DD/MM/YYYY')
    expect(month).toHaveBeenLastCalledWith('Tháng không hợp lệ, nhập theo dạng MM/YYYY')
    await userEvent.clear(screen.getByLabelText('Ngày'))
    await userEvent.tab()
    expect(day).toHaveBeenLastCalledWith(null)
  })

  it('DatePicker reports a date outside the allowed range', async () => {
    const { DatePicker } = await import('@/shared/design-system')
    const day = vi.fn()
    render(
      <DatePicker
        value={null}
        onChange={() => {}}
        minDate={dayjs('2026-11-01')}
        onInvalidChange={day}
        aria-label='Ngày'
      />
    )
    await userEvent.type(screen.getByLabelText('Ngày'), '20/10/2026')
    await userEvent.tab()
    expect(day).toHaveBeenLastCalledWith('Ngày nằm ngoài khoảng cho phép')
  })
})

it('date inputs clear a reported error when the value is set from code (review Đợt 3 #3)', async () => {
  const { DatePicker } = await import('@/shared/design-system')
  const day = vi.fn()
  const month = vi.fn()
  const Harness = () => {
    const [d, setD] = useState<Dayjs | null>(null)
    const [m, setM] = useState<Dayjs | null>(null)
    return (
      <>
        <DatePicker value={d} onChange={setD} onInvalidChange={day} aria-label='Ngày' />
        <MonthPicker value={m} onChange={setM} onInvalidChange={month} aria-label='Tháng' />
        <button
          onClick={() => {
            setD(dayjs('2026-11-02'))
            setM(dayjs('2026-11-01'))
          }}
        >
          Hôm nay
        </button>
      </>
    )
  }
  render(<Harness />)
  await userEvent.type(screen.getByLabelText('Ngày'), '99/99/2026')
  await userEvent.type(screen.getByLabelText('Tháng'), '13/2026')
  await userEvent.tab()
  expect(day).toHaveBeenLastCalledWith('Ngày không hợp lệ, nhập theo dạng DD/MM/YYYY')
  await userEvent.click(screen.getByText('Hôm nay'))
  expect(screen.getByLabelText('Ngày')).toHaveValue('02/11/2026')
  expect(day).toHaveBeenLastCalledWith(null)
  expect(month).toHaveBeenLastCalledWith(null)
})
