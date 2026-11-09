import { render, screen } from '@testing-library/react'
import { ICON_NAMES, Icon, Money, DateText, Button, StatusBadge, IconButton, Tag } from '@/shared/design-system'

it('renders every icon name, including the 18 added for the app', () => {
  expect(ICON_NAMES.length).toBe(117)
  for (const name of ICON_NAMES) {
    const { container, unmount } = render(<Icon name={name} />)
    const svg = container.querySelector('svg.sb-icon')
    expect(svg).not.toBeNull()
    expect(svg!.querySelectorAll('path').length).toBeGreaterThan(0)
    unmount()
  }
  for (const extra of ['save', 'mail', 'phone', 'tag', 'folder', 'user-add', 'caret-down'] as const) {
    expect(ICON_NAMES).toContain(extra)
  }
})

it('icon is decorative unless titled', () => {
  const { container, rerender } = render(<Icon name='save' />)
  expect(container.querySelector('svg')).toHaveAttribute('aria-hidden', 'true')
  rerender(<Icon name='save' title='Lưu' />)
  expect(screen.getByRole('img', { name: 'Lưu' })).toBeInTheDocument()
})

it('formats money the Vietnamese way with a true minus sign', () => {
  const { container } = render(<Money value={-1250000} />)
  const el = container.querySelector('.sb-money')!
  expect(el).toHaveAttribute('title', '−1.250.000 đ')
  expect(el.textContent).toBe('−1.250.000đ')
  expect(container.querySelector('.sb-money__unit')).toHaveTextContent('đ')
})

it('formats dates as DD/MM/YYYY', () => {
  render(<DateText value='2026-11-05T09:30:00' />)
  expect(screen.getByText('05/11/2026')).toBeInTheDocument()
})

it('button shows spinner and is disabled while loading', () => {
  render(
    <Button variant='primary' loading>
      Lưu
    </Button>
  )
  const btn = screen.getByRole('button', { name: /Lưu/ })
  expect(btn).toBeDisabled()
  expect(btn).toHaveAttribute('aria-busy', 'true')
  expect(btn.querySelector('.sb-spinner')).not.toBeNull()
})

it('status badge maps a backend code to its Vietnamese label', () => {
  render(<StatusBadge kind='invoice' status='COMPLETED' />)
  expect(screen.getByText('Hoàn tất')).toBeInTheDocument()
})

it('icon button exposes its label and tag remove button works', async () => {
  const remove = vi.fn()
  render(
    <>
      <IconButton icon='delete' label='Xóa' />
      <Tag onRemove={remove}>VAT 8%</Tag>
    </>
  )
  expect(screen.getByRole('button', { name: 'Xóa' })).toBeInTheDocument()
  screen.getByRole('button', { name: 'Bỏ' }).click()
  expect(remove).toHaveBeenCalled()
})
