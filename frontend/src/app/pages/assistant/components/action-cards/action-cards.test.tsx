import { render as rtlRender, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders } from 'axios'
import type { ReactElement } from 'react'
import { vi } from 'vitest'
import { ToastProvider } from '@/shared/design-system'
import aiService from '@/shared/services/ai.service'
import type { ActionCard } from '@/shared/types/ai.type'
import ActionCards from '.'
import { ERP_ACTION_EVENT } from './erp-action-event'

vi.mock('@/shared/services/ai.service', () => ({
  default: { confirmAction: vi.fn(), undoAction: vi.fn(), dismissAction: vi.fn(), getAction: vi.fn() }
}))
const svc = vi.mocked(aiService)

const render = (ui: ReactElement) => rtlRender(<ToastProvider>{ui}</ToastProvider>)

const CARD: ActionCard = {
  id: '55555555-5555-5555-5555-555555555555',
  label: 'A1',
  kind: 'set_product_tax_category',
  title: 'Đổi loại thuế sản phẩm Trà xanh 500ml',
  changes: [{ field: 'tax_category', label: 'Loại thuế GTGT', before: 'GTGT 8% (VAT8)', after: 'GTGT 10% (VAT10)' }],
  evidence: [{ label: 'C1', document_number: '48/2024/QH15', structure_path: 'Điều 9' }],
  status: 'proposed',
  expires_at: '2099-01-01T09:30:00+00:00',
  undo_until: null,
  result_detail: null
}

const ok = <T,>(data: T) => ({ data }) as never
const conflict = (code: string) =>
  new AxiosError('x', '409', undefined, undefined, {
    status: 409,
    data: { code, detail: 'x' },
    statusText: '',
    headers: {},
    config: { headers: new AxiosHeaders() }
  })

beforeEach(() => vi.clearAllMocks())

it('shows what will change, the basis and the buttons while open (spec 2026-11-21 §7)', () => {
  render(<ActionCards cards={[CARD]} />)
  expect(screen.getByText('Đổi loại thuế sản phẩm Trà xanh 500ml')).toBeInTheDocument()
  expect(screen.getByText('GTGT 8% (VAT8)')).toBeInTheDocument()
  expect(screen.getByText('GTGT 10% (VAT10)')).toBeInTheDocument()
  expect(screen.getByText(/48\/2024\/QH15/)).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Xác nhận' })).toBeEnabled()
  expect(screen.getByRole('button', { name: 'Bỏ qua' })).toBeEnabled()
})

it('confirms, then shows the applied card with an undo button', async () => {
  svc.confirmAction.mockResolvedValue(ok({ ...CARD, status: 'applied', undo_until: '2099-01-02T09:30:00+00:00' }))
  render(<ActionCards cards={[CARD]} />)
  await userEvent.click(screen.getByRole('button', { name: 'Xác nhận' }))
  expect(svc.confirmAction).toHaveBeenCalledWith(CARD.id)
  expect(await screen.findByText(/Đã áp dụng/)).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Hoàn tác' })).toBeInTheDocument()
})

it('a stale result says why and offers no button', async () => {
  svc.confirmAction.mockResolvedValue(ok({ ...CARD, status: 'stale', result_detail: 'Loại thuế hiện là VAT5' }))
  render(<ActionCards cards={[CARD]} />)
  await userEvent.click(screen.getByRole('button', { name: 'Xác nhận' }))
  expect(await screen.findByText(/Loại thuế hiện là VAT5/)).toBeInTheDocument()
  expect(screen.queryByRole('button')).toBeNull()
})

it('a conflict reloads the card instead of guessing', async () => {
  svc.confirmAction.mockRejectedValue(conflict('not_open'))
  svc.getAction.mockResolvedValue(ok({ ...CARD, status: 'applied', undo_until: null }))
  render(<ActionCards cards={[CARD]} />)
  await userEvent.click(screen.getByRole('button', { name: 'Xác nhận' }))
  await waitFor(() => expect(svc.getAction).toHaveBeenCalledWith(CARD.id))
  expect(await screen.findByText(/Đã áp dụng/)).toBeInTheDocument()
})

it('an expired or past-time proposal shows no buttons', () => {
  render(<ActionCards cards={[{ ...CARD, expires_at: '2000-01-01T00:00:00+00:00' }]} />)
  expect(screen.getByText(/Đã hết hạn/)).toBeInTheDocument()
  expect(screen.queryByRole('button')).toBeNull()
})

it('dismisses', async () => {
  svc.dismissAction.mockResolvedValue(ok({ ...CARD, status: 'dismissed' }))
  render(<ActionCards cards={[CARD]} />)
  await userEvent.click(screen.getByRole('button', { name: 'Bỏ qua' }))
  expect(await screen.findByText(/Đã bỏ qua/)).toBeInTheDocument()
})

it('a claimed card offers a retry that runs confirm; undo_claimed retries undo', async () => {
  svc.confirmAction.mockResolvedValue(ok({ ...CARD, status: 'applied', undo_until: null }))
  const { unmount } = render(<ActionCards cards={[{ ...CARD, status: 'claimed' }]} />)
  expect(screen.getByText(/Đang xử lý/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
  expect(svc.confirmAction).toHaveBeenCalledWith(CARD.id)
  expect(await screen.findByText(/Đã áp dụng/)).toBeInTheDocument()
  unmount()

  svc.undoAction.mockResolvedValue(ok({ ...CARD, status: 'undone' }))
  render(<ActionCards cards={[{ ...CARD, status: 'undo_claimed' }]} />)
  await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
  expect(svc.undoAction).toHaveBeenCalledWith(CARD.id)
})

it('shows the sync note when the result report to the assistant is pending', () => {
  render(<ActionCards cards={[{ ...CARD, status: 'applied', undo_until: null, sync_pending: true }]} />)
  expect(screen.getByText(/đang đồng bộ với Trợ lý/)).toBeInTheDocument()
})

describe('ERP refresh event', () => {
  const listen = () => {
    const seen: CustomEvent[] = []
    const handler = (e: Event) => seen.push(e as CustomEvent)
    window.addEventListener(ERP_ACTION_EVENT, handler)
    return { seen, stop: () => window.removeEventListener(ERP_ACTION_EVENT, handler) }
  }

  it('is dispatched with kind and id when a confirm applies or an undo undoes', async () => {
    const { seen, stop } = listen()
    svc.confirmAction.mockResolvedValue(ok({ ...CARD, status: 'applied', undo_until: '2099-01-02T09:30:00+00:00' }))
    svc.undoAction.mockResolvedValue(ok({ ...CARD, status: 'undone' }))
    render(<ActionCards cards={[CARD]} />)
    await userEvent.click(screen.getByRole('button', { name: 'Xác nhận' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Hoàn tác' }))
    await screen.findByText(/Đã hoàn tác/)
    stop()
    expect(seen.map((e) => e.detail)).toEqual([
      { kind: CARD.kind, id: CARD.id },
      { kind: CARD.kind, id: CARD.id }
    ])
  })

  it('is not dispatched for a stale or failed result or a dismissal', async () => {
    const { seen, stop } = listen()
    svc.confirmAction.mockResolvedValueOnce(ok({ ...CARD, status: 'stale', result_detail: 'x' }))
    svc.dismissAction.mockResolvedValue(ok({ ...CARD, status: 'dismissed' }))
    const first = render(<ActionCards cards={[CARD]} />)
    await userEvent.click(screen.getByRole('button', { name: 'Xác nhận' }))
    await screen.findByText(/Dữ liệu đã thay đổi/)
    first.unmount()
    svc.confirmAction.mockResolvedValueOnce(ok({ ...CARD, status: 'failed' }))
    const second = render(<ActionCards cards={[CARD]} />)
    await userEvent.click(screen.getByRole('button', { name: 'Xác nhận' }))
    await screen.findByText(/Không thực hiện được/)
    second.unmount()
    render(<ActionCards cards={[CARD]} />)
    await userEvent.click(screen.getByRole('button', { name: 'Bỏ qua' }))
    await screen.findByText(/Đã bỏ qua/)
    stop()
    expect(seen).toEqual([])
  })
})
