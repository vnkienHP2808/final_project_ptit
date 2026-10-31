import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import PurchaseOrderToolbar from './components/purchase-order-toolbar'

vi.mock('./components/supplier-select', () => ({ default: () => <div /> }))

it('a mistyped date keeps the current date filter and the box shows that date again (review Đợt 3 #2)', async () => {
  const onDateChange = vi.fn()
  render(
    <PurchaseOrderToolbar
      date='2026-10-31'
      total={3}
      onSupplierChange={() => {}}
      onDateChange={onDateChange}
      onReset={() => {}}
    />
  )
  const input = screen.getByLabelText('Lọc theo ngày nhập')
  expect(input).toHaveValue('31/10/2026')
  await userEvent.clear(input)
  await userEvent.type(input, '31/11/2026')
  await userEvent.tab()
  expect(onDateChange).not.toHaveBeenCalledWith(undefined)
  // Ô hiện lại ngày đang lọc để khớp với danh sách đang hiển thị
  expect(input).toHaveValue('31/10/2026')
  // Xóa trắng ô thì mới bỏ lọc ngày
  await userEvent.clear(input)
  await userEvent.tab()
  expect(onDateChange).toHaveBeenLastCalledWith(undefined)
})
