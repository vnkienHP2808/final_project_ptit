import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Dialog, StateView, Alert, Toast } from '@/shared/design-system'

it('Dialog renders into document.body and closes on Escape', async () => {
  const close = vi.fn()
  const { container } = render(
    <Dialog open title='Xóa sản phẩm' onClose={close}>
      Nội dung
    </Dialog>
  )
  expect(container.querySelector('[role=dialog]')).toBeNull()
  expect(screen.getByRole('dialog', { name: 'Xóa sản phẩm' })).toBeInTheDocument()
  await userEvent.keyboard('{Escape}')
  expect(close).toHaveBeenCalledTimes(1)
})

it('Escape closes only the top dialog when two are stacked', async () => {
  const closeOuter = vi.fn()
  const closeInner = vi.fn()
  render(
    <Dialog open title='Ngoài' onClose={closeOuter}>
      <Dialog open title='Trong' onClose={closeInner}>
        x
      </Dialog>
    </Dialog>
  )
  await userEvent.keyboard('{Escape}')
  expect(closeInner).toHaveBeenCalledTimes(1)
  expect(closeOuter).not.toHaveBeenCalled()
})

it('Dialog closes on overlay mousedown but not inside the panel', async () => {
  const close = vi.fn()
  render(
    <Dialog open title='Hộp thoại' onClose={close}>
      <p>Bên trong</p>
    </Dialog>
  )
  await userEvent.click(screen.getByText('Bên trong'))
  expect(close).not.toHaveBeenCalled()
  await userEvent.click(document.querySelector('.sb-overlay')!)
  expect(close).toHaveBeenCalledTimes(1)
})

it('Dialog with open=false renders nothing and ignores Escape', async () => {
  const close = vi.fn()
  render(<Dialog open={false} title='Ẩn' onClose={close} />)
  expect(screen.queryByRole('dialog')).toBeNull()
  await userEvent.keyboard('{Escape}')
  expect(close).not.toHaveBeenCalled()
})

it('StateView error is announced and uses the preset title', () => {
  render(<StateView kind='error' code='ERR-500' />)
  expect(screen.getByRole('alert')).toHaveTextContent('Không tải được dữ liệu')
  expect(screen.getByText('ERR-500')).toBeInTheDocument()
})

it('Alert and Toast close buttons call onClose', async () => {
  const a = vi.fn()
  const t = vi.fn()
  render(
    <>
      <Alert tone='warning' title='Lưu ý' onClose={a} />
      <Toast tone='danger' title='Lỗi' onClose={t} />
    </>
  )
  const [alertClose, toastClose] = screen.getAllByRole('button', { name: 'Đóng' })
  await userEvent.click(alertClose)
  await userEvent.click(toastClose)
  expect(a).toHaveBeenCalled()
  expect(t).toHaveBeenCalled()
})

it('Dialog size adds its own modifier class', () => {
  render(<Dialog open title='Nhỏ' size='sm' />)
  expect(screen.getByRole('dialog')).toHaveClass('sb-dialog', 'sb-dialog--sm')
})

describe('final review fixes', () => {
  it('clicking the overlay while a menu is open closes only the menu', async () => {
    const { DropdownMenu, Button } = await import('@/shared/design-system')
    const close = vi.fn()
    render(
      <Dialog open title='Hộp thoại' onClose={close}>
        <DropdownMenu trigger={<Button>Mở</Button>} items={[{ key: 'a', label: 'A' }]} />
      </Dialog>
    )
    await userEvent.click(screen.getByRole('button', { name: 'Mở' }))
    expect(screen.getByRole('menu')).toBeInTheDocument()
    await userEvent.click(document.querySelector('.sb-overlay')!)
    await waitFor(() => expect(screen.queryByRole('menu')).toBeNull())
    expect(close).not.toHaveBeenCalled()
    await userEvent.click(document.querySelector('.sb-overlay')!)
    expect(close).toHaveBeenCalledTimes(1)
  })

  it('moves focus into the dialog, traps Tab and returns focus to the opener', async () => {
    const { useState } = await import('react')
    const Harness = () => {
      const [open, setOpen] = useState(false)
      return (
        <>
          <button onClick={() => setOpen(true)}>Mở hộp</button>
          <Dialog
            open={open}
            title='Sửa'
            onClose={() => setOpen(false)}
            footer={<button onClick={() => setOpen(false)}>Lưu</button>}
          >
            <input aria-label='Tên' />
          </Dialog>
        </>
      )
    }
    render(<Harness />)
    const opener = screen.getByRole('button', { name: 'Mở hộp' })
    await userEvent.click(opener)
    await waitFor(() => expect(screen.getByLabelText('Tên')).toHaveFocus())
    await userEvent.tab()
    await userEvent.tab()
    await userEvent.tab()
    // Tab đi vòng trong hộp: Tên → Đóng(x)? → Lưu → quay lại, không ra ngoài trang
    expect(document.activeElement?.closest('[role=dialog]')).not.toBeNull()
    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(opener).toHaveFocus())
  })
})

it('closeOnBackdrop={false} keeps the dialog open on a backdrop click but Escape still closes', async () => {
  const close = vi.fn()
  render(
    <Dialog open title='Chính sách thuế' onClose={close} closeOnBackdrop={false}>
      <p>Bậc thuế</p>
    </Dialog>
  )
  await userEvent.click(document.querySelector('.sb-overlay')!)
  expect(close).not.toHaveBeenCalled()
  await userEvent.keyboard('{Escape}')
  expect(close).toHaveBeenCalledTimes(1)
})
