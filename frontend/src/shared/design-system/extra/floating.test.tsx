import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { DropdownMenu, Combobox, Button, Dialog, Popover } from '@/shared/design-system'

it('DropdownMenu opens, navigates with arrows and selects with Enter', async () => {
  const pick = vi.fn()
  render(
    <DropdownMenu
      trigger={<Button>Tài khoản</Button>}
      items={[
        { key: 'pw', label: 'Đổi mật khẩu', onSelect: () => {} },
        { key: 'sep', type: 'divider' },
        { key: 'out', label: 'Đăng xuất', danger: true, onSelect: pick }
      ]}
    />
  )
  const trigger = screen.getByRole('button', { name: 'Tài khoản' })
  expect(trigger).toHaveAttribute('aria-expanded', 'false')
  await userEvent.click(trigger)
  expect(screen.getByRole('menu')).toBeInTheDocument()
  expect(screen.getAllByRole('menuitem')).toHaveLength(2)
  await userEvent.keyboard('{ArrowDown}{ArrowDown}{Enter}')
  expect(pick).toHaveBeenCalledTimes(1)
  await waitFor(() => expect(screen.queryByRole('menu')).toBeNull())
})

it('DropdownMenu ignores disabled items', async () => {
  const pick = vi.fn()
  render(
    <DropdownMenu trigger={<Button>Mở</Button>} items={[{ key: 'a', label: 'Khóa', disabled: true, onSelect: pick }]} />
  )
  await userEvent.click(screen.getByRole('button', { name: 'Mở' }))
  await userEvent.click(screen.getByRole('menuitem', { name: 'Khóa' }))
  expect(pick).not.toHaveBeenCalled()
})

it('Escape inside a dialog closes only the menu', async () => {
  const closeDialog = vi.fn()
  render(
    <Dialog open title='Hộp thoại' onClose={closeDialog}>
      <DropdownMenu trigger={<Button>Mở</Button>} items={[{ key: 'a', label: 'A' }]} />
    </Dialog>
  )
  await userEvent.click(screen.getByRole('button', { name: 'Mở' }))
  expect(screen.getByRole('menu')).toBeInTheDocument()
  await userEvent.keyboard('{Escape}')
  await waitFor(() => expect(screen.queryByRole('menu')).toBeNull())
  expect(closeDialog).not.toHaveBeenCalled()
  await userEvent.keyboard('{Escape}')
  expect(closeDialog).toHaveBeenCalledTimes(1)
})

it('clicking outside closes a popover', async () => {
  render(
    <>
      <p>Ngoài</p>
      <Popover trigger={<Button>Chi tiết</Button>}>
        <div>Nội dung nổi</div>
      </Popover>
    </>
  )
  await userEvent.click(screen.getByRole('button', { name: 'Chi tiết' }))
  expect(screen.getByText('Nội dung nổi')).toBeInTheDocument()
  await userEvent.click(screen.getByText('Ngoài'))
  await waitFor(() => expect(screen.queryByText('Nội dung nổi')).toBeNull())
})

const opts = [
  { id: 1, name: 'Sữa tươi' },
  { id: 2, name: 'Bánh mì' }
]

it('Combobox filters client-side ignoring Vietnamese accents and returns the chosen option', async () => {
  const change = vi.fn()
  render(
    <Combobox
      value={null}
      onChange={change}
      options={opts}
      getLabel={(o) => o.name}
      getKey={(o) => o.id}
      placeholder='Chọn sản phẩm'
    />
  )
  await userEvent.type(screen.getByPlaceholderText('Chọn sản phẩm'), 'banh')
  expect(screen.queryByRole('option', { name: 'Sữa tươi' })).toBeNull()
  await userEvent.click(screen.getByRole('option', { name: 'Bánh mì' }))
  expect(change).toHaveBeenCalledWith(opts[1])
})

it('Combobox keyboard: arrow + Enter picks, shows empty text when nothing matches', async () => {
  const Wrapper = () => {
    const [v, setV] = useState<(typeof opts)[number] | null>(null)
    return (
      <Combobox
        value={v}
        onChange={setV}
        options={opts}
        getLabel={(o) => o.name}
        getKey={(o) => o.id}
        placeholder='Chọn'
        emptyText='Không có sản phẩm'
      />
    )
  }
  render(<Wrapper />)
  const input = screen.getByPlaceholderText('Chọn')
  await userEvent.type(input, 'xyz')
  expect(screen.getByText('Không có sản phẩm')).toBeInTheDocument()
  await userEvent.clear(input)
  await userEvent.type(input, 'sua')
  await userEvent.keyboard('{ArrowDown}{Enter}')
  await waitFor(() => expect(input).toHaveValue('Sữa tươi'))
})

it('Combobox with onSearch delegates filtering to the server (debounced)', async () => {
  const search = vi.fn()
  render(
    <Combobox
      value={null}
      onChange={() => {}}
      options={opts}
      onSearch={search}
      getLabel={(o) => o.name}
      getKey={(o) => o.id}
      placeholder='Tìm'
    />
  )
  await userEvent.type(screen.getByPlaceholderText('Tìm'), 'zz')
  // Đang chờ server: không hiện gợi ý cũ
  expect(screen.queryAllByRole('option')).toHaveLength(0)
  expect(screen.getByText('Đang tìm…')).toBeInTheDocument()
  await waitFor(() => expect(search).toHaveBeenLastCalledWith('zz'))
  expect(search).toHaveBeenCalledTimes(1)
  // Không lọc phía client: vẫn thấy cả hai lựa chọn do server trả về
  expect(screen.getAllByRole('option')).toHaveLength(2)
})

it('Combobox with onSearch never lets Enter pick a stale suggestion while the search is pending', async () => {
  const pick = vi.fn()
  const Harness = () => {
    const [results, setResults] = useState(opts)
    const [loading, setLoading] = useState(false)
    const [v, setV] = useState<(typeof opts)[number] | null>(null)
    return (
      <Combobox
        value={v}
        onChange={(o) => {
          setV(o)
          pick(o)
        }}
        options={results}
        loading={loading}
        onSearch={(q) => {
          setLoading(true)
          setTimeout(() => {
            setResults(opts.filter((o) => o.name.toLowerCase().includes(q)))
            setLoading(false)
          }, 50)
        }}
        getLabel={(o) => o.name}
        getKey={(o) => o.id}
        placeholder='Tìm'
      />
    )
  }
  render(<Harness />)
  const input = screen.getByPlaceholderText('Tìm')
  await userEvent.type(input, 'bánh')
  await userEvent.keyboard('{ArrowDown}{Enter}')
  expect(pick).not.toHaveBeenCalled()
  expect(screen.getByText('Đang tìm…')).toBeInTheDocument()
  // Server trả "loading" xong vẫn chưa có kết quả mới thì vẫn là "Đang tìm…"
  await waitFor(() => expect(screen.getByRole('option', { name: 'Bánh mì' })).toBeInTheDocument())
  expect(screen.queryByRole('option', { name: 'Sữa tươi' })).toBeNull()
  await userEvent.keyboard('{ArrowDown}{Enter}')
  expect(pick).toHaveBeenCalledWith(opts[1])
})

it('foldVietnamese strips accents and đ', async () => {
  const { foldVietnamese } = await import('./normalize')
  expect(foldVietnamese('  Đường Phèn ')).toBe('duong phen')
})

it('Combobox drops a half-typed query when focus leaves and reopens on click', async () => {
  const Wrapper = () => {
    const [v, setV] = useState<(typeof opts)[number] | null>(opts[0])
    return (
      <>
        <Combobox
          value={v}
          onChange={setV}
          options={opts}
          getLabel={(o) => o.name}
          getKey={(o) => o.id}
          placeholder='Chọn'
        />
        <button>Sau</button>
      </>
    )
  }
  render(<Wrapper />)
  const input = screen.getByPlaceholderText('Chọn')
  await userEvent.click(input)
  await userEvent.type(input, 'bá')
  await userEvent.tab()
  await waitFor(() => expect(screen.queryByRole('listbox')).toBeNull())
  expect(input).toHaveValue('Sữa tươi')
  await userEvent.click(input)
  await userEvent.keyboard('{Escape}')
  await waitFor(() => expect(screen.queryByRole('listbox')).toBeNull())
  await userEvent.click(input)
  expect(screen.getByRole('listbox')).toBeInTheDocument()
})

it('closing a popover with Escape lets an input inside report its invalid text first (review Đợt 5 #1)', async () => {
  const { NumberInput } = await import('@/shared/design-system')
  const invalid = vi.fn()
  render(
    <Popover trigger={<Button>Mở ô</Button>}>
      <NumberInput value={1} onChange={() => {}} max={1} onInvalidChange={invalid} aria-label='Công' />
    </Popover>
  )
  await userEvent.click(screen.getByRole('button', { name: 'Mở ô' }))
  const input = screen.getByLabelText('Công')
  await userEvent.clear(input)
  await userEvent.type(input, '2')
  await userEvent.keyboard('{Escape}')
  await waitFor(() => expect(screen.queryByLabelText('Công')).toBeNull())
  expect(invalid).toHaveBeenLastCalledWith('Giá trị tối đa là 1')
})
