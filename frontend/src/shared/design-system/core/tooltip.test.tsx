import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { DataTable, IconButton, Tooltip } from '@/shared/design-system'

it('does not mount hidden action tooltips inside a table, and portals an open tooltip outside its scroll container', async () => {
  const user = userEvent.setup()
  const { container } = render(
    <DataTable
      rowKey='id'
      layout='fit'
      rows={[{ id: 1, name: 'Khách hàng' }]}
      columns={[
        { key: 'name', title: 'Khách hàng' },
        {
          key: 'actions',
          title: 'Thao tác',
          width: 120,
          render: () => <IconButton icon='eye' label='Xem chi tiết hóa đơn của khách hàng' />
        }
      ]}
    />
  )
  const scrollContainer = container.querySelector('.sb-table-wrap')!
  expect(document.querySelector('.sb-tooltip__bubble')).toBeNull()
  const button = screen.getByRole('button', { name: 'Xem chi tiết hóa đơn của khách hàng' })
  await user.hover(button)
  const popup = await screen.findByRole('tooltip')
  expect(scrollContainer).not.toContainElement(popup)
  expect(popup).toHaveStyle({ position: 'fixed' })
  expect(button.getAttribute('aria-describedby')).toContain(popup.id)
  await user.unhover(button)
  await waitFor(() => expect(screen.queryByRole('tooltip')).toBeNull())
})

it('shows help on keyboard focus and closes it on Escape without moving focus from the action', async () => {
  const user = userEvent.setup()
  render(<IconButton icon='bulb' label='Chuyển sang giao diện tối' />)
  await user.tab()
  expect(await screen.findByRole('tooltip')).toHaveTextContent('Chuyển sang giao diện tối')
  await user.keyboard('{Escape}')
  expect(screen.queryByRole('tooltip')).toBeNull()
  expect(screen.getByRole('button', { name: 'Chuyển sang giao diện tối' })).toHaveFocus()
})

it('keeps tooltip content outside a clipped container and supports non-button triggers', async () => {
  const user = userEvent.setup()
  const { container } = render(
    <div style={{ overflow: 'auto', width: 160 }}>
      <Tooltip content='Số liệu dashboard được cache 10 phút. Bấm làm mới để tải lại từ cơ sở dữ liệu.'>
        <span>Cache 10 phút</span>
      </Tooltip>
    </div>
  )
  await user.hover(screen.getByText('Cache 10 phút'))
  expect(await screen.findByRole('tooltip')).toBeInTheDocument()
  expect(within(container).queryByRole('tooltip')).toBeNull()
})

it('still explains a disabled action on hover', async () => {
  const user = userEvent.setup()
  render(
    <Tooltip content='Bảng lương đã khóa, không sửa được'>
      <button disabled>Sửa</button>
    </Tooltip>
  )
  await user.hover(screen.getByRole('button', { name: 'Sửa' }).parentElement!)
  expect(await screen.findByRole('tooltip')).toHaveTextContent('Bảng lương đã khóa')
})
