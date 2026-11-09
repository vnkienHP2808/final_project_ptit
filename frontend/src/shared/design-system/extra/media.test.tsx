import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import dayjs, { type Dayjs } from 'dayjs'
import { useState } from 'react'
import {
  DatePicker,
  DateRangePicker,
  Dialog,
  ImagePreview,
  ImageUploadGrid,
  NumberInput,
  Pagination,
  parseVnNumber
} from '@/shared/design-system'

describe('Dialog xl', () => {
  it('adds the xl modifier', () => {
    render(<Dialog open title='Bán hàng' size='xl' />)
    expect(screen.getByRole('dialog')).toHaveClass('sb-dialog', 'sb-dialog--xl')
  })
})

describe('Pagination page size', () => {
  it('changes the page size when the handler is given', async () => {
    const size = vi.fn()
    render(<Pagination page={1} pageSize={20} total={95} onChange={() => {}} onPageSizeChange={size} />)
    await userEvent.selectOptions(screen.getByLabelText('Số dòng mỗi trang'), '50')
    expect(size).toHaveBeenCalledWith(50)
  })

  it('shows no size selector without the handler', () => {
    render(<Pagination page={1} pageSize={20} total={95} />)
    expect(screen.queryByLabelText('Số dòng mỗi trang')).toBeNull()
  })
})

const images = [
  { src: 'a.png', alt: 'Ảnh 1' },
  { src: 'b.png', alt: 'Ảnh 2' }
]

describe('ImagePreview', () => {
  it('opens, moves with arrow keys and closes with Escape', async () => {
    render(<ImagePreview images={images} />)
    await userEvent.click(screen.getByRole('button', { name: 'Xem ảnh lớn' }))
    expect(screen.getByText('1/2')).toBeInTheDocument()
    await userEvent.keyboard('{ArrowRight}')
    expect(screen.getByText('2/2')).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'Ảnh 2' })).toBeInTheDocument()
    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByText('2/2')).toBeNull())
  })

  it('inside a dialog, Escape closes the viewer first', async () => {
    const close = vi.fn()
    render(
      <Dialog open title='Chi tiết' onClose={close}>
        <ImagePreview images={images} />
      </Dialog>
    )
    await userEvent.click(screen.getByRole('button', { name: 'Xem ảnh lớn' }))
    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByText('1/2')).toBeNull())
    expect(close).not.toHaveBeenCalled()
    await userEvent.keyboard('{Escape}')
    expect(close).toHaveBeenCalledTimes(1)
  })

  it('without images shows a placeholder thumb', () => {
    const { container } = render(<ImagePreview images={[]} />)
    expect(container.querySelector('.sb-thumb')).not.toBeNull()
    expect(screen.queryByRole('button', { name: 'Xem ảnh lớn' })).toBeNull()
  })
})

describe('ImageUploadGrid', () => {
  const existing = [
    { id: 1, url: 'x.png', name: 'x.png' },
    { id: 2, url: 'y.png', name: 'y.png' }
  ]

  it('toggles delete and primary on existing images', async () => {
    const del = vi.fn()
    const primary = vi.fn()
    render(
      <ImageUploadGrid
        existing={existing}
        deletedIds={[2]}
        primaryId={1}
        onToggleDelete={del}
        onTogglePrimary={primary}
        newFiles={[]}
        onNewFilesChange={() => {}}
      />
    )
    expect(screen.getByRole('button', { name: 'Ảnh chính x.png' })).toHaveAttribute('aria-pressed', 'true')
    await userEvent.click(screen.getByRole('button', { name: 'Xóa ảnh x.png' }))
    expect(del).toHaveBeenCalledWith(1)
    expect(screen.getByRole('button', { name: 'Khôi phục ảnh y.png' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Ảnh chính y.png' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Ảnh chính x.png' }))
    expect(primary).toHaveBeenCalledWith(1)
  })

  it('adds and removes new files and revokes previews', async () => {
    const create = vi.fn((f: Blob) => 'blob:' + (f as File).name)
    const revoke = vi.fn()
    Object.assign(URL, { createObjectURL: create, revokeObjectURL: revoke })
    const Harness = () => {
      const [files, setFiles] = useState<File[]>([])
      return (
        <ImageUploadGrid
          existing={[]}
          deletedIds={[]}
          onToggleDelete={() => {}}
          onTogglePrimary={() => {}}
          newFiles={files}
          onNewFilesChange={setFiles}
        />
      )
    }
    const { unmount } = render(<Harness />)
    const input = document.querySelector('input[type=file]') as HTMLInputElement
    await userEvent.upload(input, [
      new File(['a'], 'a.png', { type: 'image/png' }),
      new File(['b'], 'b.png', { type: 'image/png' })
    ])
    expect(screen.getByRole('img', { name: 'a.png' })).toHaveAttribute('src', 'blob:a.png')
    await userEvent.click(screen.getByRole('button', { name: 'Bỏ ảnh a.png' }))
    expect(screen.queryByRole('img', { name: 'a.png' })).toBeNull()
    expect(revoke).toHaveBeenCalledWith('blob:a.png')
    unmount()
    expect(revoke).toHaveBeenCalledWith('blob:b.png')
  })
})

describe('reset of half-typed inputs (Đợt 1 minor #7)', () => {
  it('NumberInput clears garbage when resetKey changes', async () => {
    const Harness = () => {
      const [v, setV] = useState<number | null>(null)
      const [k, setK] = useState(0)
      return (
        <>
          <NumberInput value={v} onChange={setV} resetKey={k} aria-label='Số' />
          <button onClick={() => setK((x) => x + 1)}>Xóa lọc</button>
        </>
      )
    }
    render(<Harness />)
    const input = screen.getByLabelText('Số')
    await userEvent.type(input, 'abc')
    await userEvent.tab()
    expect(input).toHaveAttribute('aria-invalid', 'true')
    await userEvent.click(screen.getByText('Xóa lọc'))
    expect(input).toHaveValue('')
    expect(input).not.toHaveAttribute('aria-invalid')
  })

  it('DatePicker and DateRangePicker clear garbage when resetKey changes', async () => {
    const Harness = () => {
      const [d, setD] = useState<Dayjs | null>(null)
      const [r, setR] = useState<[Dayjs | null, Dayjs | null]>([null, null])
      const [k, setK] = useState(0)
      return (
        <>
          <DatePicker value={d} onChange={setD} resetKey={k} aria-label='Ngày' />
          <DateRangePicker value={r} onChange={setR} resetKey={k} />
          <button onClick={() => setK((x) => x + 1)}>Xóa lọc</button>
        </>
      )
    }
    render(<Harness />)
    const day = screen.getByLabelText('Ngày')
    const from = screen.getByLabelText('Từ ngày')
    await userEvent.type(day, '31/02/2026')
    await userEvent.type(from, '99/99/2026')
    await userEvent.tab()
    expect(day).toHaveAttribute('aria-invalid', 'true')
    expect(from).toHaveAttribute('aria-invalid', 'true')
    await userEvent.click(screen.getByText('Xóa lọc'))
    expect(day).toHaveValue('')
    expect(from).toHaveValue('')
    expect(day).not.toHaveAttribute('aria-invalid')
    expect(from).not.toHaveAttribute('aria-invalid')
    expect(dayjs).toBeDefined()
  })
})

describe('decimal fields reject a dot (Đợt 1 minor #10)', () => {
  it('parser keeps reading dots as thousand groups; a lone decimal dot is invalid', () => {
    expect(parseVnNumber('8.5', { decimals: 1 })).toBeNull()
    expect(parseVnNumber('1.500')).toBe(1500)
    expect(parseVnNumber('1,5', { decimals: 2 })).toBe(1.5)
  })

  it('NumberInput with decimals refuses an ambiguous "1.500" but accepts its own formatted value', async () => {
    const change = vi.fn()
    const { rerender } = render(<NumberInput value={null} onChange={change} decimals={2} aria-label='Khối lượng' />)
    const input = screen.getByLabelText('Khối lượng')
    await userEvent.type(input, '1.500')
    await userEvent.tab()
    expect(input).toHaveAttribute('aria-invalid', 'true')
    expect(input).toHaveAttribute('title', 'Dùng dấu phẩy cho phần thập phân')
    rerender(<NumberInput value={1500} onChange={change} decimals={2} aria-label='Khối lượng' />)
    expect(input).toHaveValue('1.500')
    await userEvent.click(input)
    await userEvent.tab()
    expect(input).not.toHaveAttribute('aria-invalid')
  })

  it('NumberInput explains the comma rule when the dot cannot be a decimal point', async () => {
    render(<NumberInput value={null} onChange={() => {}} decimals={1} aria-label='Cân nặng' />)
    const input = screen.getByLabelText('Cân nặng')
    // 2 chữ số sau dấu chấm mà ô chỉ nhận 1 chữ số thập phân
    await userEvent.type(input, '8.55')
    await userEvent.tab()
    expect(input).toHaveAttribute('aria-invalid', 'true')
    expect(input).toHaveAttribute('title', 'Dùng dấu phẩy cho phần thập phân')
  })
})

describe('NumberInput after review Đợt 2', () => {
  it.each([
    ['7.5', 2, 7.5, '7,5'],
    ['12.25', 2, 12.25, '12,25'],
    ['8.5', 1, 8.5, '8,5'],
    ['−0.5', 2, -0.5, '−0,5']
  ])('reads "%s" with decimals=%i as a decimal number', async (typed, decimals, expected, shown) => {
    const change = vi.fn()
    render(<NumberInput value={null} onChange={change} decimals={decimals} aria-label='Số' />)
    const input = screen.getByLabelText('Số')
    await userEvent.type(input, typed)
    expect(change).toHaveBeenLastCalledWith(expected)
    await userEvent.tab()
    expect(input).toHaveValue(shown)
    expect(input).not.toHaveAttribute('aria-invalid')
  })

  it('still treats "1.500" as ambiguous when decimals ≤ 2', async () => {
    const change = vi.fn()
    render(<NumberInput value={null} onChange={change} decimals={2} aria-label='Số' />)
    await userEvent.type(screen.getByLabelText('Số'), '1.500')
    await userEvent.tab()
    expect(screen.getByLabelText('Số')).toHaveAttribute('aria-invalid', 'true')
    expect(change).not.toHaveBeenCalledWith(1500)
    expect(change).toHaveBeenLastCalledWith(null)
  })

  it.each([
    ['abc', {}, 'Giá trị không hợp lệ'],
    ['1.500', { decimals: 2 }, 'Dùng dấu phẩy cho phần thập phân'],
    ['-3', { min: 0 }, 'Giá trị tối thiểu là 0'],
    ['150', { max: 100 }, 'Giá trị tối đa là 100'],
    ['1.000.000', { max: 1000 }, 'Giá trị tối đa là 1.000']
  ])('reports "%s" %o on blur as "%s"', async (typed, props, message) => {
    const invalid = vi.fn()
    render(<NumberInput value={null} onChange={() => {}} onInvalidChange={invalid} aria-label='Số' {...props} />)
    await userEvent.type(screen.getByLabelText('Số'), typed)
    expect(invalid).not.toHaveBeenCalled()
    await userEvent.tab()
    expect(invalid).toHaveBeenLastCalledWith(message)
  })

  it.each(['', '42'])('reports null on blur when the text is "%s"', async (typed) => {
    const invalid = vi.fn()
    render(<NumberInput value={null} onChange={() => {}} onInvalidChange={invalid} aria-label='Số' />)
    const input = screen.getByLabelText('Số')
    await userEvent.click(input)
    if (typed) await userEvent.type(input, typed)
    await userEvent.tab()
    expect(invalid).toHaveBeenLastCalledWith(null)
  })

  it('reports the error when Enter submits without leaving the field', async () => {
    const invalid = vi.fn()
    render(<NumberInput value={null} onChange={() => {}} onInvalidChange={invalid} aria-label='Số' />)
    await userEvent.type(screen.getByLabelText('Số'), 'abc{Enter}')
    expect(invalid).toHaveBeenLastCalledWith('Giá trị không hợp lệ')
  })

  it('clears the reported error when the outside value or resetKey changes', async () => {
    const invalid = vi.fn()
    const { rerender } = render(
      <NumberInput value={null} onChange={() => {}} onInvalidChange={invalid} resetKey={0} aria-label='Số' />
    )
    const input = screen.getByLabelText('Số')
    await userEvent.type(input, 'abc')
    await userEvent.tab()
    expect(invalid).toHaveBeenLastCalledWith('Giá trị không hợp lệ')
    rerender(<NumberInput value={5} onChange={() => {}} onInvalidChange={invalid} resetKey={0} aria-label='Số' />)
    expect(invalid).toHaveBeenLastCalledWith(null)
    expect(input).toHaveValue('5')

    await userEvent.clear(input)
    await userEvent.type(input, 'xyz')
    await userEvent.tab()
    expect(invalid).toHaveBeenLastCalledWith('Giá trị không hợp lệ')
    rerender(<NumberInput value={5} onChange={() => {}} onInvalidChange={invalid} resetKey={1} aria-label='Số' />)
    expect(invalid).toHaveBeenLastCalledWith(null)
    expect(input).toHaveValue('5')
  })

  it('clears the reported error as soon as a valid value is typed again', async () => {
    const invalid = vi.fn()
    render(<NumberInput value={5} onChange={() => {}} onInvalidChange={invalid} aria-label='Số' />)
    const input = screen.getByLabelText('Số')
    await userEvent.clear(input)
    await userEvent.type(input, 'abc')
    await userEvent.tab()
    expect(invalid).toHaveBeenLastCalledWith('Giá trị không hợp lệ')
    await userEvent.type(input, '{Backspace}{Backspace}{Backspace}5')
    expect(invalid).toHaveBeenLastCalledWith(null)
  })
})
