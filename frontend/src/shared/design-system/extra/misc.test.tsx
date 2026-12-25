import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { FileUpload, Progress, PasswordInput, SearchInput, Divider, Text, Heading } from '@/shared/design-system'

const fileOf = (name: string, bytes: number, type = 'application/pdf') => new File(['x'.repeat(bytes)], name, { type })

const UploadHarness = (props: { accept?: string; maxSizeMb?: number; multiple?: boolean }) => {
  const [files, setFiles] = useState<File[]>([])
  return <FileUpload {...props} files={files} onChange={setFiles} />
}

it('FileUpload keeps valid files, rejects oversize ones with a message and removes on demand', async () => {
  render(<UploadHarness multiple maxSizeMb={0.001} />)
  const input = document.querySelector('input[type=file]') as HTMLInputElement
  await userEvent.upload(input, [fileOf('nho.pdf', 500), fileOf('to.pdf', 5000)])
  expect(screen.getByText('nho.pdf')).toBeInTheDocument()
  expect(screen.queryByText('to.pdf')).toBeNull()
  expect(screen.getByRole('alert')).toHaveTextContent(/to\.pdf.*vượt quá/)
  await userEvent.click(screen.getByRole('button', { name: 'Bỏ tệp nho.pdf' }))
  expect(screen.queryByText('nho.pdf')).toBeNull()
})

it('FileUpload rejects a file type outside accept', async () => {
  render(<UploadHarness accept='.xlsx,.csv' />)
  const input = document.querySelector('input[type=file]') as HTMLInputElement
  await userEvent.upload(input, fileOf('anh.png', 10, 'image/png'), { applyAccept: false })
  expect(screen.queryByText('anh.png', { selector: '.sb-upload__name' })).toBeNull()
  expect(screen.getByRole('alert')).toHaveTextContent(/anh\.png.*không đúng định dạng/)
})

it('FileUpload drop zone opens the picker from the keyboard', async () => {
  render(<UploadHarness />)
  const input = document.querySelector('input[type=file]') as HTMLInputElement
  const click = vi.spyOn(input, 'click')
  screen.getByRole('button', { name: /Kéo thả tệp/ }).focus()
  await userEvent.keyboard('{Enter}')
  expect(click).toHaveBeenCalled()
})

it('Progress clamps the value', () => {
  render(<Progress value={150} label='Đang tải' />)
  expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '100')
})

it('PasswordInput toggles visibility', async () => {
  render(<PasswordInput aria-label='Mật khẩu' />)
  const input = screen.getByLabelText('Mật khẩu')
  expect(input).toHaveAttribute('type', 'password')
  await userEvent.click(screen.getByRole('button', { name: 'Hiện mật khẩu' }))
  expect(input).toHaveAttribute('type', 'text')
  expect(screen.getByRole('button', { name: 'Ẩn mật khẩu' })).toBeInTheDocument()
})

it('SearchInput: Enter searches, clear button empties', async () => {
  const search = vi.fn()
  const Harness = () => {
    const [v, setV] = useState('')
    return <SearchInput value={v} onChange={setV} onSearch={search} />
  }
  render(<Harness />)
  const input = screen.getByPlaceholderText('Tìm kiếm')
  await userEvent.type(input, 'sữa{Enter}')
  expect(search).toHaveBeenCalledWith('sữa')
  await userEvent.click(screen.getByRole('button', { name: 'Xóa' }))
  expect(input).toHaveValue('')
})

it('Divider, Text and Heading render semantic elements', () => {
  render(
    <>
      <Heading level={2}>Hóa đơn</Heading>
      <Text tone='muted' as='p'>
        Ghi chú
      </Text>
      <Divider label='hoặc' />
    </>
  )
  expect(screen.getByRole('heading', { level: 2, name: 'Hóa đơn' })).toBeInTheDocument()
  expect(screen.getByText('Ghi chú').tagName).toBe('P')
  expect(screen.getByRole('separator')).toHaveTextContent('hoặc')
})
