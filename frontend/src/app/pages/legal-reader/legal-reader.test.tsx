// Trang đọc toàn văn: mock legal.service; router thật để kiểm link và chuyển từ ?number= sang /legal/read/:id
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { ToastProvider } from '@/shared/design-system'
import { AssistantPanelContext, type AssistantPanelApi } from '@/app/layout/assistant-panel/assistant-panel.context'
import type { LegalReading } from '@/shared/types/legal.type'
import LegalReaderPage from './index'

const svc = vi.hoisted(() => ({ reading: vi.fn(), chunks: vi.fn(), originalFile: vi.fn(), list: vi.fn() }))
vi.mock('@/shared/services/legal.service', () => ({ default: svc }))

const ok = <T,>(data: T) => Promise.resolve({ data })

const ARTICLE_3 = 'Điều 3. Thuế suất\n1. Thuế suất 10% theo khoản 1 Điều 1 Luật này.\na) Hàng hóa;'
const reading = (over: Partial<LegalReading> = {}): LegalReading => ({
  document: {
    document_id: 'd1',
    document_number: '48/2024/QH15',
    title: 'Luật Thuế giá trị gia tăng',
    document_type: 'luat',
    issuer: 'Quốc hội',
    issued_date: '2024-11-26',
    effective_from: '2025-07-01',
    effective_to: null,
    status: 'active',
    effective_status: 'active',
    tax_types: ['VAT'],
    chunk_count: 10,
    active_version_id: 'v1',
    pending_version: null,
    updated_at: '2026-11-01T00:00:00Z'
  },
  relations: {
    outgoing: [],
    incoming: [
      {
        relation_id: 'r1',
        relation_type: 'amends',
        document_id: 'd2',
        document_number: '149/2025/QH15',
        title: 'Luật sửa đổi',
        status: 'active',
        effective_from: '2026-01-01',
        affected_paths: ['Điều 3'],
        note: null
      }
    ]
  },
  version: {
    version_id: 'v1',
    version_no: 2,
    review_status: 'published',
    is_active: true,
    published_at: '2026-10-01T00:00:00Z',
    file_ext: 'pdf'
  },
  preamble: ['Căn cứ Hiến pháp nước Cộng hòa xã hội chủ nghĩa Việt Nam;'],
  blocks: [
    {
      kind: 'chapter',
      chunk_id: null,
      path: null,
      label: 'Chương I',
      title: 'QUY ĐỊNH CHUNG',
      content: null,
      amended_by: []
    },
    {
      kind: 'article',
      chunk_id: 'c1',
      path: 'Điều 1',
      label: null,
      title: null,
      content: 'Điều 1. Phạm vi điều chỉnh\nLuật này quy định về thuế GTGT.',
      amended_by: []
    },
    {
      kind: 'article',
      chunk_id: 'c3',
      path: 'Điều 3',
      label: null,
      title: null,
      content: ARTICLE_3,
      amended_by: [
        { document_id: 'd2', document_number: '149/2025/QH15', relation_type: 'amends', effective_from: '2026-01-01' }
      ]
    }
  ],
  appendices: [{ chunk_id: 'a1', label: 'Phụ lục I', title: 'Danh mục hàng hóa', is_form: false, length: 40 }],
  references: {},
  focus: null,
  outline_available: true,
  ...over
})

const Where = () => {
  const loc = useLocation()
  return <div data-testid='where'>{loc.pathname + loc.search}</div>
}

const panel: AssistantPanelApi = {
  open: false,
  toggle: vi.fn(),
  close: vi.fn(),
  openWith: vi.fn(),
  openWithDraft: vi.fn()
}

const renderAt = (url: string) =>
  render(
    <ToastProvider>
      <AssistantPanelContext.Provider value={panel}>
        <MemoryRouter initialEntries={[url]}>
          <Routes>
            <Route path='/legal/read/:documentId?' element={<LegalReaderPage />} />
            <Route path='/legal' element={<div>Trang Kho luật</div>} />
          </Routes>
          <Where />
        </MemoryRouter>
      </AssistantPanelContext.Provider>
    </ToastProvider>
  )

beforeEach(() => {
  vi.clearAllMocks()
  Element.prototype.scrollIntoView = vi.fn()
})

it('hiện tờ giấy: đầu văn bản, căn cứ, Chương, Điều và dải sửa đổi', async () => {
  svc.reading.mockReturnValue(ok(reading()))
  renderAt('/legal/read/d1')
  const paper = await screen.findByRole('article', { name: 'Toàn văn 48/2024/QH15' })
  expect(within(paper).getByText('Số: 48/2024/QH15')).toBeInTheDocument()
  expect(within(paper).getByText('LUẬT')).toBeInTheDocument()
  expect(within(paper).getByText(/Căn cứ Hiến pháp/)).toBeInTheDocument()
  expect(within(paper).getByText('CHƯƠNG I')).toBeInTheDocument()
  expect(within(paper).getByText('Điều 3. Thuế suất').closest('p')).toHaveClass('is-heading')
  expect(within(paper).getByText(/Điều này được sửa đổi bởi/)).toBeInTheDocument()
  // "khoản 1 Điều 1 Luật này" là link trong cùng văn bản
  expect(within(paper).getByRole('link', { name: 'khoản 1 Điều 1' })).toHaveAttribute('href', '#dieu-1')
  expect(svc.reading).toHaveBeenCalledWith('d1', { versionId: null, chunkId: null })
})

it('mở từ trích dẫn: tô đúng đoạn trong Điều', async () => {
  const start = ARTICLE_3.indexOf('1. Thuế suất')
  svc.reading.mockReturnValue(
    ok(
      reading({
        focus: {
          chunk_id: 'k1',
          version_id: 'v1',
          block_chunk_id: 'c3',
          start,
          end: start + 17,
          status: 'active',
          replaced_by: null
        }
      })
    )
  )
  const { container } = renderAt('/legal/read/d1?chunk=k1')
  await screen.findByText('Điều 3. Thuế suất')
  const marked = container.querySelectorAll('mark.is-focus')
  expect([...marked].map((m) => m.textContent).join('')).toBe('1. Thuế suất 10% ')
  expect(svc.reading).toHaveBeenCalledWith('d1', { versionId: null, chunkId: 'k1' })
})

it('tìm trong văn bản không phân biệt dấu, đếm và chuyển kết quả', async () => {
  svc.reading.mockReturnValue(ok(reading()))
  const { container } = renderAt('/legal/read/d1')
  await screen.findByText('Điều 3. Thuế suất')
  await userEvent.type(screen.getByRole('searchbox', { name: 'Tìm trong văn bản' }), 'thue suat')
  expect(screen.getByText('1/2')).toBeInTheDocument()
  expect(container.querySelector('mark.is-current')?.textContent).toBe('Thuế suất')
  await userEvent.click(screen.getByRole('button', { name: 'Kết quả sau' }))
  expect(screen.getByText('2/2')).toBeInTheDocument()
})

it('phụ lục tải khi mở và hiện chữ', async () => {
  svc.reading.mockReturnValue(ok(reading()))
  svc.chunks.mockReturnValue(ok({ items: [{ content: 'PHỤ LỤC I\nDanh mục' }] }))
  renderAt('/legal/read/d1')
  await screen.findByText('Điều 3. Thuế suất')
  expect(svc.chunks).not.toHaveBeenCalled()
  await userEvent.click(screen.getByRole('button', { name: 'Phụ lục (1)' }))
  expect(await screen.findByText('PHỤ LỤC I')).toBeInTheDocument()
  expect(svc.chunks).toHaveBeenCalledWith('d1', { chunk_id: 'a1', size: 1 })
})

it('Hỏi Trợ lý điền sẵn câu hỏi vào panel bên phải', async () => {
  svc.reading.mockReturnValue(ok(reading()))
  renderAt('/legal/read/d1')
  const info = await screen.findByRole('complementary', { name: 'Thông tin văn bản' })
  await userEvent.click(within(info).getByRole('button', { name: /Hỏi Trợ lý về văn bản này/ }))
  expect(panel.openWithDraft).toHaveBeenCalledWith('Theo 48/2024/QH15, ')
})

it('bản cũ: cảnh báo và nút về bản đang dùng', async () => {
  svc.reading.mockReturnValue(ok(reading({ version: { ...reading().version, is_active: false, version_no: 1 } })))
  renderAt('/legal/read/d1?version=v0')
  expect(await screen.findByText(/Bạn đang xem bản cũ/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Về bản đang dùng' }))
  expect(screen.getByTestId('where')).toHaveTextContent(/^\/legal\/read\/d1$/)
})

it('link cũ theo số hiệu chuyển sang trang đọc của văn bản tìm được', async () => {
  svc.list.mockReturnValue(ok({ items: [{ document_id: 'd1', document_number: '48/2024/QH15' }] }))
  svc.reading.mockReturnValue(ok(reading()))
  renderAt('/legal/read?number=48%2F2024%2FQH15&chunk=k9')
  await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('/legal/read/d1?chunk=k9'))
})

it('không tìm thấy số hiệu thì báo', async () => {
  svc.list.mockReturnValue(ok({ items: [] }))
  renderAt('/legal/read?number=1%2F2000%2FTT-BTC')
  expect(await screen.findByText('Không tìm thấy văn bản 1/2000/TT-BTC trong kho.')).toBeInTheDocument()
})
