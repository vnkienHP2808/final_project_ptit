import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Sidebar, Pagination, Breadcrumbs, TopBar, Tabs } from '@/shared/design-system'

const sections = [
  { items: [{ key: '/', label: 'Trang chủ', icon: 'home' as const }] },
  { title: 'Kho & mua hàng', items: [{ key: '/products', label: 'Sản phẩm', icon: 'shopping' as const }] }
]

it('Sidebar marks the active item and calls onNavigate', async () => {
  const go = vi.fn()
  render(<Sidebar sections={sections} activeKey='/products' onNavigate={go} />)
  const item = screen.getByRole('button', { name: /Sản phẩm/ })
  expect(item).toHaveAttribute('aria-current', 'page')
  expect(screen.getByText('Kho & mua hàng')).toBeInTheDocument()
  await userEvent.click(item)
  expect(go).toHaveBeenCalledWith('/products')
})

it('Sidebar renderItem lets the app supply its own link element', () => {
  render(
    <Sidebar
      sections={sections}
      activeKey='/'
      renderItem={(item, p) => (
        <a key={item.key} href={item.key} className={p.className} aria-current={p['aria-current']} title={p.title}>
          {p.children}
        </a>
      )}
    />
  )
  const link = screen.getByRole('link', { name: /Trang chủ/ })
  expect(link).toHaveAttribute('href', '/')
  expect(link).toHaveAttribute('aria-current', 'page')
  expect(link).toHaveClass('sb-navitem', 'sb-navitem--active')
})

it('Sidebar collapse toggle is labelled by its state', async () => {
  const toggle = vi.fn()
  render(<Sidebar sections={sections} collapsed onToggleCollapse={toggle} />)
  await userEvent.click(screen.getByRole('button', { name: 'Mở rộng menu' }))
  expect(toggle).toHaveBeenCalled()
})

it('Pagination shows the range and moves to the next page', async () => {
  const change = vi.fn()
  render(<Pagination page={1} pageSize={20} total={95} unit='sản phẩm' onChange={change} />)
  expect(screen.getByText('1–20 trong 95 sản phẩm')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Trang trước' })).toBeDisabled()
  await userEvent.click(screen.getByRole('button', { name: 'Trang sau' }))
  expect(change).toHaveBeenCalledWith(2)
})

it('Breadcrumbs mark the last item as current', () => {
  render(<Breadcrumbs items={[{ label: 'Trang chủ', href: '/' }, { label: 'Sản phẩm' }]} />)
  expect(screen.getByText('Sản phẩm')).toHaveAttribute('aria-current', 'page')
  expect(screen.getByRole('link', { name: 'Trang chủ' })).toHaveAttribute('href', '/')
})

it('TopBar user button opens the account menu', async () => {
  const open = vi.fn()
  render(<TopBar user={{ name: 'Trần Thu Hà', role: 'Kế toán' }} onUserClick={open} />)
  await userEvent.click(screen.getByRole('button', { name: 'Mở menu tài khoản' }))
  expect(open).toHaveBeenCalled()
})

it('Tabs mark the selected tab', async () => {
  const change = vi.fn()
  render(
    <Tabs
      value='a'
      onChange={change}
      tabs={[
        { value: 'a', label: 'Thông tin' },
        { value: 'b', label: 'Lịch sử' }
      ]}
    />
  )
  expect(screen.getByRole('tab', { name: 'Thông tin' })).toHaveAttribute('aria-selected', 'true')
  await userEvent.click(screen.getByRole('tab', { name: 'Lịch sử' }))
  expect(change).toHaveBeenCalledWith('b')
})
