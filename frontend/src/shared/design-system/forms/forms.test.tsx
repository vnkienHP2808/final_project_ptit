import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useForm } from 'react-hook-form'
import { Field, Input, Select, Textarea, SegmentedControl } from '@/shared/design-system'

it('Input, Select and Textarea work with react-hook-form register', async () => {
  let submitted: { name: string; group: string; note: string } | null = null
  const Form = () => {
    const { register, handleSubmit } = useForm<{ name: string; group: string; note: string }>()
    return (
      <form onSubmit={handleSubmit((v) => (submitted = v))}>
        <Field label='Tên'>
          <Input {...register('name')} aria-label='Tên' />
        </Field>
        <Select {...register('group')} aria-label='Nhóm' options={['Bán lẻ', 'Bán sỉ']} placeholder='Chọn nhóm' />
        <Textarea {...register('note')} aria-label='Ghi chú' />
        <button type='submit'>Lưu</button>
      </form>
    )
  }
  render(<Form />)
  await userEvent.type(screen.getByLabelText('Tên'), 'Sữa')
  await userEvent.selectOptions(screen.getByLabelText('Nhóm'), 'Bán sỉ')
  await userEvent.type(screen.getByLabelText('Ghi chú'), 'Giao sáng')
  await userEvent.click(screen.getByRole('button', { name: 'Lưu' }))
  expect(submitted).toEqual({ name: 'Sữa', group: 'Bán sỉ', note: 'Giao sáng' })
})

it('Field shows the error instead of the hint, and Input marks itself invalid', () => {
  render(
    <Field label='Tên' hint='Gợi ý' error='Vui lòng nhập tên'>
      <Input error aria-label='Tên' />
    </Field>
  )
  expect(screen.getByRole('alert')).toHaveTextContent('Vui lòng nhập tên')
  expect(screen.queryByText('Gợi ý')).toBeNull()
  expect(screen.getByLabelText('Tên')).toHaveAttribute('aria-invalid', 'true')
})

it('Input clear button appears only with a value and calls onClear', async () => {
  const clear = vi.fn()
  const { rerender } = render(<Input aria-label='Tìm' clearable value='' onChange={() => {}} onClear={clear} />)
  expect(screen.queryByRole('button', { name: 'Xóa' })).toBeNull()
  rerender(<Input aria-label='Tìm' clearable value='sữa' onChange={() => {}} onClear={clear} />)
  await userEvent.click(screen.getByRole('button', { name: 'Xóa' }))
  expect(clear).toHaveBeenCalled()
})

it('SegmentedControl reports the chosen value', async () => {
  const change = vi.fn()
  render(
    <SegmentedControl
      value='day'
      onChange={change}
      options={[
        { value: 'day', label: 'Ngày' },
        { value: 'month', label: 'Tháng' }
      ]}
    />
  )
  expect(screen.getByRole('button', { name: 'Ngày' })).toHaveAttribute('aria-pressed', 'true')
  await userEvent.click(screen.getByRole('button', { name: 'Tháng' }))
  expect(change).toHaveBeenCalledWith('month')
})
