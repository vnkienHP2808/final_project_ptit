import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { DataTable, StateView, TransactionSummary, StatCard, FilterBar, type DataColumn } from '@/shared/design-system'

interface Row {
  id: number
  name: string
  total: number
}

const rows: Row[] = [
  { id: 1, name: 'Sữa', total: 50000 },
  { id: 2, name: 'Bánh', total: 30000 }
]
const columns: DataColumn<Row>[] = [
  { key: 'name', title: 'Tên', sortable: true },
  { key: 'total', title: 'Tổng', align: 'num' }
]

it('DataTable renders rows and a summary footer spanning every column', () => {
  render(<DataTable rows={rows} columns={columns} rowKey='id' selectable summary={<span>Tổng cộng 80.000 đ</span>} />)
  expect(screen.getByText('Sữa')).toBeInTheDocument()
  const cell = screen.getByText('Tổng cộng 80.000 đ').closest('td')!
  expect(cell.closest('tfoot')).not.toBeNull()
  expect(cell).toHaveAttribute('colspan', '3')
  expect(cell).toHaveClass('sb-table__summary')
})

it('DataTable hides the summary while loading or empty', () => {
  const { rerender } = render(<DataTable rows={rows} columns={columns} loading summary='Tổng' />)
  expect(screen.queryByText('Tổng', { selector: 'td' })).toBeNull()
  rerender(<DataTable rows={[]} columns={columns} summary='Tổng' empty={<StateView kind='empty' compact />} />)
  expect(screen.getByText('Chưa có dữ liệu')).toBeInTheDocument()
  expect(document.querySelector('tfoot')).toBeNull()
})

it('DataTable selection: select all and per-row', async () => {
  const change = vi.fn()
  render(<DataTable rows={rows} columns={columns} selectable selected={[1]} onSelectChange={change} />)
  await userEvent.click(screen.getByLabelText('Chọn tất cả'))
  expect(change).toHaveBeenLastCalledWith([1, 2])
  const second = screen.getAllByLabelText('Chọn dòng')[1]
  await userEvent.click(second)
  expect(change).toHaveBeenLastCalledWith([1, 2])
})

it('DataTable sortable header toggles direction', async () => {
  const sort = vi.fn()
  render(<DataTable rows={rows} columns={columns} sort={{ key: 'name', dir: 'asc' }} onSort={sort} />)
  const header = screen.getByRole('columnheader', { name: /Tên/ })
  expect(header).toHaveAttribute('aria-sort', 'ascending')
  await userEvent.click(header)
  expect(sort).toHaveBeenCalledWith({ key: 'name', dir: 'desc' })
})

it('TransactionSummary formats numbers as money', () => {
  render(<TransactionSummary lines={[{ label: 'Tiền hàng', value: 80000 }]} total={{ label: 'Tổng', value: 86400 }} />)
  const total = screen.getByText('Tổng').parentElement!
  expect(within(total).getByTitle('86.400 đ')).toBeInTheDocument()
})

it('StatCard shows a signed percentage delta with a true minus', () => {
  render(<StatCard label='Doanh thu' value='12,5 tr' delta={-3.2} />)
  expect(screen.getByText(/−3,2%/)).toBeInTheDocument()
})

it('FilterBar reset is disabled without active chips', () => {
  const { rerender } = render(<FilterBar onReset={() => {}} />)
  expect(screen.getByRole('button', { name: /Xóa lọc/ })).toBeDisabled()
  rerender(<FilterBar onReset={() => {}} chips={[{ key: 'g', label: 'Nhóm: VIP' }]} />)
  expect(screen.getByRole('button', { name: /Xóa lọc/ })).toBeEnabled()
})

it('inputs inside a DataTable cell fill the cell and never widen the column (review Đợt 2)', async () => {
  const { readFileSync } = await import('node:fs')
  const { join } = await import('node:path')
  const css = readFileSync(join(__dirname, 'data.css'), 'utf8').replace(/\s+/g, ' ')
  // Ô nhập rộng 100% ô; <input> không mang chiều rộng mặc định (~20 ký tự) để cột giữ đúng `width` đã đặt
  expect(css).toMatch(/\.sb-table td > \.sb-input \{[^}]*width: 100%/)
  expect(css).toMatch(/\.sb-table td \.sb-input__control \{[^}]*width: 0/)
})

it('a column marked sticky right stays visible while the table scrolls sideways', () => {
  render(
    <DataTable
      rows={rows}
      columns={[...columns, { key: 'actions', title: 'Thao tác', sticky: 'right', render: () => <button>Sửa</button> }]}
      rowKey='id'
    />
  )
  expect(screen.getByRole('columnheader', { name: 'Thao tác' })).toHaveClass('sb-col-sticky-right')
  for (const cell of screen.getAllByRole('button', { name: 'Sửa' })) {
    expect(cell.closest('td')).toHaveClass('sb-col-sticky-right')
  }
})

it('a sticky-right header cell keeps sticking even when the header itself is not sticky (review Đợt 4 #5)', () => {
  render(
    <DataTable
      rows={rows}
      stickyHeader={false}
      columns={[...columns, { key: 'actions', title: 'Thao tác', sticky: 'right', render: () => null }]}
      rowKey='id'
    />
  )
  expect(screen.getByRole('columnheader', { name: 'Thao tác' }).style.position).not.toBe('static')
  expect(screen.getByRole('columnheader', { name: 'Tên' }).style.position).toBe('static')
})

it('a clickable row ignores clicks on buttons, links and inputs inside it', async () => {
  const open = vi.fn()
  const edit = vi.fn()
  render(
    <DataTable
      rows={rows}
      rowKey='id'
      onRowClick={open}
      columns={[
        ...columns,
        { key: 'actions', title: 'Thao tác', render: (r) => <button onClick={() => edit(r.id)}>Sửa {r.name}</button> }
      ]}
    />
  )
  await userEvent.click(screen.getByRole('button', { name: 'Sửa Sữa' }))
  expect(edit).toHaveBeenCalledWith(1)
  expect(open).not.toHaveBeenCalled()
  await userEvent.click(screen.getByText('Bánh'))
  expect(open).toHaveBeenCalledWith(rows[1])
})

it('a clickable row is reachable by keyboard and opens with Enter or Space (Đợt 8)', async () => {
  const open = vi.fn()
  render(<DataTable rows={rows} columns={columns} rowKey='id' onRowClick={open} />)
  const row = screen.getByText('Sữa').closest('tr')!
  expect(row).toHaveAttribute('tabindex', '0')
  row.focus()
  await userEvent.keyboard('{Enter}')
  expect(open).toHaveBeenLastCalledWith(rows[0])
  screen.getByText('Bánh').closest('tr')!.focus()
  await userEvent.keyboard(' ')
  expect(open).toHaveBeenLastCalledWith(rows[1])
  expect(open).toHaveBeenCalledTimes(2)
})

it('a clickable row ends with a › chevron column; chevron={false} hides it (Đợt 8)', () => {
  const { rerender, container } = render(<DataTable rows={rows} columns={columns} rowKey='id' onRowClick={() => {}} />)
  // Ô tiêu đề cột mũi tên ẩn với trình đọc màn hình nên đếm thẻ th
  expect(container.querySelectorAll('thead th')).toHaveLength(columns.length + 1)
  const row = screen.getByText('Sữa').closest('tr')!
  expect(row.lastElementChild).toHaveClass('sb-table__chevron')
  rerender(<DataTable rows={rows} columns={columns} rowKey='id' onRowClick={() => {}} chevron={false} />)
  expect(container.querySelectorAll('thead th')).toHaveLength(columns.length)
  // Bảng không bấm được thì không có cột mũi tên
  rerender(<DataTable rows={rows} columns={columns} rowKey='id' />)
  expect(container.querySelectorAll('thead th')).toHaveLength(columns.length)
  expect(screen.getByText('Sữa').closest('tr')!).not.toHaveAttribute('tabindex')
})
