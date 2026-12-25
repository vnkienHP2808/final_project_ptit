// Trang Kho luật: mock legal.service và người đăng nhập; router thật để kiểm tham số URL (?status=, ?doc=, ?chunk=)
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { RoleCode } from '@/shared/types/auth.type'
import type {
  LegalChunkView,
  LegalDocumentDetail,
  LegalDocumentSummary,
  LegalListQuery,
  LegalVersionPreview
} from '@/shared/types/legal.type'
import LegalPage from './index'

const svc = vi.hoisted(() => ({
  list: vi.fn(),
  count: vi.fn(),
  get: vi.fn(),
  chunks: vi.fn(),
  preview: vi.fn(),
  audit: vi.fn(),
  inspect: vi.fn(),
  upload: vi.fn(),
  uploadVersion: vi.fn(),
  publish: vi.fn(),
  reject: vi.fn(),
  restore: vi.fn(),
  withdraw: vi.fn(),
  reinstate: vi.fn(),
  update: vi.fn(),
  remove: vi.fn(),
  suggestions: vi.fn(),
  closeSuggestion: vi.fn()
}))
const auth = vi.hoisted(() => ({ roles: ['OWNER'] as RoleCode[] }))

vi.mock('@/shared/services/legal.service', () => ({ default: svc }))
vi.mock('@/shared/hook/useAuthenHook', () => ({ default: () => ({ user: { userId: 1, roles: auth.roles } }) }))

const ok = <T,>(data: T) => Promise.resolve({ data })
const aiError = (status: number, code: string) =>
  Promise.reject(
    Object.assign(new Error(code), { isAxiosError: true, response: { status, data: { code, detail: 'english' } } })
  )

const summary = (over: Partial<LegalDocumentSummary> = {}): LegalDocumentSummary => ({
  document_id: 'd-old',
  document_number: '219/2013/TT-BTC',
  title: 'Hướng dẫn thi hành Luật Thuế giá trị gia tăng',
  document_type: 'thong_tu',
  issuer: 'Bộ Tài chính',
  issued_date: '2013-12-31',
  effective_from: '2014-01-01',
  effective_to: null,
  status: 'active',
  effective_status: 'superseded',
  tax_types: ['VAT'],
  chunk_count: 120,
  active_version_id: 'v-old-1',
  pending_version: null,
  updated_at: '2026-11-01T00:00:00Z',
  ...over
})

const OLD = summary()
const NEW = summary({
  document_id: 'd-new',
  document_number: '69/2025/TT-BTC',
  title: 'Hướng dẫn Luật Thuế GTGT 2024',
  effective_from: '2025-07-01',
  effective_status: 'active',
  active_version_id: 'v-new-1',
  chunk_count: 80
})

const detail = (base: LegalDocumentSummary, over: Partial<LegalDocumentDetail> = {}): LegalDocumentDetail => ({
  ...base,
  created_at: '2026-10-29T00:00:00Z',
  uploaded_by: null,
  error: null,
  chunk_counts: { active: base.chunk_count },
  relations: { incoming: [], outgoing: [] },
  versions: base.active_version_id
    ? [
        {
          version_id: base.active_version_id,
          version_no: 1,
          review_status: 'published',
          file_hash: null,
          minio_key: 'k',
          uploaded_by: null,
          created_at: '2026-10-29T00:00:00Z',
          published_at: '2026-10-29T00:00:00Z',
          published_by: null,
          ingest_report: { articles: 20, clauses: 60 },
          pending_relations: []
        }
      ]
    : [],
  ...over
})

const DETAILS: Record<string, LegalDocumentDetail> = {
  'd-old': detail(OLD, {
    relations: {
      outgoing: [],
      incoming: [
        {
          relation_id: 'r1',
          relation_type: 'replaces',
          document_id: 'd-new',
          document_number: '69/2025/TT-BTC',
          title: NEW.title,
          status: 'active',
          effective_from: '2025-07-01',
          affected_paths: [],
          note: null
        }
      ]
    }
  }),
  'd-new': detail(NEW)
}

const chunk = (over: Partial<LegalChunkView> = {}): LegalChunkView => ({
  chunk_id: 'c1',
  content: 'Điều 5. Thuế suất 10% áp dụng với hàng hóa, dịch vụ không quy định tại Điều 3 và Điều 4.',
  document_version_id: 'v-new-1',
  effective_from: '2025-07-01',
  effective_to: null,
  level: 'dieu',
  order_no: 5,
  status: 'active',
  structure_path: 'Điều 5',
  tax_types: ['VAT'],
  token_count: 40,
  replaced_by: null,
  ...over
})

const COUNTS: Record<string, number> = { active: 208, awaiting_review: 1, superseded: 16, expired: 54 }

let location = ''
const Where = () => {
  location = useLocation().search
  return null
}

const renderAt = (path = '/legal') =>
  render(
    <MemoryRouter initialEntries={[path]}>
      <ToastProvider>
        <ConfirmProvider>
          <Routes>
            <Route path='/legal' element={<LegalPage />} />
          </Routes>
          <Where />
        </ConfirmProvider>
      </ToastProvider>
    </MemoryRouter>
  )

const listCalls = () => svc.list.mock.calls.map(([q]) => q as LegalListQuery)
const params = () => new URLSearchParams(location)

const NOTHING_READ = {
  fields: {
    document_number: null,
    document_type: null,
    title: null,
    issuer: null,
    issued_date: null,
    effective_from: null,
    effective_to: null
  },
  source: 'none',
  readable: true,
  reason: null
}

beforeEach(() => {
  vi.clearAllMocks()
  auth.roles = ['OWNER']
  svc.inspect.mockImplementation(() => ok(NOTHING_READ))
  location = ''
  svc.list.mockImplementation((q: LegalListQuery) =>
    ok({ items: q.q === '69/2025/TT-BTC' ? [NEW] : [OLD, NEW], page: 1, size: 20, total: q.q ? 1 : 2 })
  )
  svc.count.mockImplementation((status: string) => Promise.resolve(COUNTS[status]))
  svc.get.mockImplementation((id: string) => ok(DETAILS[id]))
  svc.chunks.mockImplementation((_id: string, p: { chunk_id?: string }) =>
    ok({
      items: p.chunk_id
        ? [chunk({ chunk_id: p.chunk_id, structure_path: 'Điều 3 > Khoản 1', level: 'khoan' })]
        : [chunk()],
      page: 1,
      size: 20,
      total: 1
    })
  )
  svc.audit.mockImplementation(() => ok({ items: [], page: 1, size: 50, total: 0 }))
})

describe('danh sách', () => {
  it('hiện văn bản, thẻ đếm; bấm thẻ thì lọc trên URL, bấm lại thì bỏ lọc', async () => {
    renderPage()
    expect(await screen.findByText('219/2013/TT-BTC')).toBeInTheDocument()
    expect(screen.getByText('69/2025/TT-BTC')).toBeInTheDocument()
    const queue = await screen.findByRole('button', { name: 'Chờ duyệt: 1 văn bản' })
    expect(screen.getByRole('button', { name: 'Bị thay thế: 16 văn bản' })).toBeInTheDocument()
    await userEvent.click(queue)
    await waitFor(() => expect(params().get('status')).toBe('awaiting_review'))
    expect(listCalls()[listCalls().length - 1]?.status).toBe('awaiting_review')
    await userEvent.click(queue)
    await waitFor(() => expect(params().get('status')).toBeNull())
  })

  it('người chỉ đọc không thấy nút tải lên hay menu thao tác', async () => {
    auth.roles = ['ACCOUNTANT']
    renderPage()
    await userEvent.click(await screen.findByText('219/2013/TT-BTC'))
    expect(await screen.findByRole('tab', { name: 'Thông tin' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Tải văn bản lên' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Thao tác khác' })).toBeNull()
  })
})

const renderPage = (path?: string) => renderAt(path)

describe('chi tiết văn bản', () => {
  it('mở bảng chi tiết, có quan hệ "bị thay thế bởi" và bấm sang văn bản kia', async () => {
    renderPage()
    await userEvent.click(await screen.findByText('219/2013/TT-BTC'))
    await waitFor(() => expect(params().get('doc')).toBe('d-old'))
    const relations = await screen.findByRole('region', { name: 'Quan hệ với văn bản khác' })
    expect(within(relations).getByText('Bị thay thế bởi')).toBeInTheDocument()
    await userEvent.click(within(relations).getByRole('button', { name: '69/2025/TT-BTC' }))
    await waitFor(() => expect(params().get('doc')).toBe('d-new'))
    expect(svc.get).toHaveBeenLastCalledWith('d-new')
  })

  it('tab Nội dung đọc liền mạch các đoạn đang dùng', async () => {
    renderPage('/legal?doc=d-new&tab=content')
    expect(await screen.findByText(/Thuế suất 10%/)).toBeInTheDocument()
    expect(svc.chunks).toHaveBeenCalledWith('d-new', expect.objectContaining({ status: 'active', reading: true }))
  })

  it('link từ trích dẫn của Trợ lý tìm văn bản theo số hiệu và mở đúng đoạn', async () => {
    renderPage('/legal?number=69%2F2025%2FTT-BTC&chunk=c-cited')
    const cited = await screen.findByRole('region', { name: 'Đoạn được trích dẫn' })
    expect(within(cited).getByText('Điều 3 > Khoản 1')).toBeInTheDocument()
    expect(params().get('doc')).toBe('d-new')
    expect(params().get('number')).toBeNull()
    expect(svc.chunks).toHaveBeenCalledWith('d-new', expect.objectContaining({ chunk_id: 'c-cited' }))
  })
})

it('số hiệu trong link không có trong kho thì báo, không mở văn bản khác có nhắc tới số hiệu đó', async () => {
  svc.list.mockImplementation(() => ok({ items: [NEW], page: 1, size: 10, total: 1 }))
  renderPage('/legal?number=181%2F2025%2FN%C4%90-CP&chunk=c1')
  expect(await screen.findByText('Không tìm thấy văn bản 181/2025/NĐ-CP trong kho.')).toBeInTheDocument()
  expect(params().get('doc')).toBeNull()
})

describe('người duyệt', () => {
  it('tải văn bản lên: bắt buộc file, gửi đủ thông tin rồi mở văn bản mới', async () => {
    svc.upload.mockImplementation(() => ok({ document_id: 'd-new', job_id: 'j', version_id: 'v2', status: 'queued' }))
    const { container } = renderPage()
    await userEvent.click(await screen.findByRole('button', { name: 'Tải văn bản lên' }))
    const dialog = screen.getByRole('dialog', { name: 'Tải văn bản lên' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tải lên' }))
    expect(within(dialog).getByText('Chọn file .pdf, .docx hoặc .html')).toBeInTheDocument()
    expect(svc.upload).not.toHaveBeenCalled()

    const file = new File(['x'], 'tt.docx', {
      type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    })
    await userEvent.upload(document.body.querySelector('input[type=file]') as HTMLInputElement, file)
    await userEvent.type(within(dialog).getByLabelText(/^Số hiệu/), '70/2026/TT-BTC')
    await userEvent.type(within(dialog).getByLabelText(/^Tên văn bản/), 'Thông tư mới')
    await userEvent.click(within(dialog).getByText('GTGT'))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Thêm' }))
    await userEvent.type(within(dialog).getByLabelText('Số hiệu văn bản bị tác động'), '219/2013/TT-BTC')
    await userEvent.type(within(dialog).getByLabelText('Áp dụng từ ngày'), '01/01/2027')
    await userEvent.tab()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tải lên' }))
    await waitFor(() => expect(svc.upload).toHaveBeenCalledTimes(1))
    expect(svc.upload.mock.calls[0][0]).toMatchObject({
      file,
      document_number: '70/2026/TT-BTC',
      title: 'Thông tư mới',
      document_type: 'thong_tu',
      tax_types: ['VAT'],
      relations: [
        { relation_type: 'replaces', target_document_number: '219/2013/TT-BTC', effective_from: '2027-01-01' }
      ]
    })
    await waitFor(() => expect(params().get('doc')).toBe('d-new'))
    expect(container).toBeTruthy()
  })

  it('chọn file thì điền sẵn các ô đọc được, không ghi đè ô người duyệt đã gõ', async () => {
    svc.inspect.mockImplementation(() =>
      ok({
        ...NOTHING_READ,
        fields: {
          ...NOTHING_READ.fields,
          document_number: '441/2026/NĐ-CP',
          document_type: 'nghi_dinh',
          title: 'Nghị định quy định chi tiết Luật Thuế giá trị gia tăng',
          issuer: 'Chính phủ',
          issued_date: '2026-12-14',
          effective_from: '2027-01-01'
        },
        source: 'text'
      })
    )
    svc.upload.mockImplementation(() => ok({ document_id: 'd-new', job_id: 'j', version_id: 'v2', status: 'queued' }))
    renderPage()
    await userEvent.click(await screen.findByRole('button', { name: 'Tải văn bản lên' }))
    const dialog = screen.getByRole('dialog', { name: 'Tải văn bản lên' })
    await userEvent.type(within(dialog).getByLabelText(/^Tên văn bản/), 'Tên tự gõ')
    const file = new File(['x'], 'nd.docx', {
      type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    })
    await userEvent.upload(document.body.querySelector('input[type=file]') as HTMLInputElement, file)
    expect(
      await within(dialog).findByText('Đã điền sẵn 5 ô theo nội dung văn bản. Kiểm tra lại trước khi tải lên.')
    ).toBeInTheDocument()
    expect(svc.inspect).toHaveBeenCalledWith(file)
    expect(within(dialog).getByLabelText(/^Số hiệu/)).toHaveValue('441/2026/NĐ-CP')
    expect(within(dialog).getByLabelText(/^Tên văn bản/)).toHaveValue('Tên tự gõ')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tải lên' }))
    await waitFor(() => expect(svc.upload).toHaveBeenCalledTimes(1))
    expect(svc.upload.mock.calls[0][0]).toMatchObject({
      document_number: '441/2026/NĐ-CP',
      document_type: 'nghi_dinh',
      title: 'Tên tự gõ',
      issuer: 'Chính phủ',
      issued_date: '2026-12-14',
      effective_from: '2027-01-01'
    })
  })

  it('file PDF scan: báo sẽ chép bằng model khi nạp, hoặc không nạp được khi quá dài; vẫn điền theo tên file', async () => {
    const scan = (readable: boolean, reason: string) =>
      ok({
        fields: { ...NOTHING_READ.fields, document_number: '441/2026/NĐ-CP', document_type: 'nghi_dinh' },
        source: 'filename',
        readable,
        reason
      })
    svc.inspect.mockImplementationOnce(() => scan(true, 'scanned_pdf'))
    svc.inspect.mockImplementationOnce(() => scan(false, 'too_many_scanned_pages'))
    renderPage()
    await userEvent.click(await screen.findByRole('button', { name: 'Tải văn bản lên' }))
    const dialog = screen.getByRole('dialog', { name: 'Tải văn bản lên' })
    const input = document.body.querySelector('input[type=file]') as HTMLInputElement
    await userEvent.upload(input, new File(['x'], '441_2026_ndcp_14122026-signed.pdf', { type: 'application/pdf' }))
    expect(await within(dialog).findByText(/dùng model đọc ảnh để chép lại chữ/)).toHaveTextContent(
      'Đã điền sẵn 2 ô theo tên file.'
    )
    expect(within(dialog).getByLabelText(/^Số hiệu/)).toHaveValue('441/2026/NĐ-CP')
    await userEvent.upload(input, new File(['y'], 'dai.pdf', { type: 'application/pdf' }))
    expect(await within(dialog).findByText(/quá dài để chép lại bằng model/)).toBeInTheDocument()
  })

  it('lỗi của AI hiện bằng câu tiếng Việt theo mã', async () => {
    svc.uploadVersion.mockImplementation(() => aiError(409, 'duplicate_file'))
    renderPage('/legal?doc=d-new')
    await userEvent.click(await screen.findByRole('button', { name: 'Thao tác khác' }))
    await userEvent.click(screen.getByRole('menuitem', { name: 'Tải phiên bản mới' }))
    const dialog = screen.getByRole('dialog', { name: /Tải phiên bản mới/ })
    expect(within(dialog).getByLabelText(/^Số hiệu/)).toBeDisabled()
    await userEvent.upload(
      document.body.querySelector('input[type=file]') as HTMLInputElement,
      new File(['x'], 'tt.pdf', { type: 'application/pdf' })
    )
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tải lên' }))
    expect(await within(dialog).findByText('File này giống hệt một phiên bản đã tải lên trước đó.')).toBeInTheDocument()
  })

  const PENDING = detail(NEW, { pending_version: { version_id: 'v-new-2', version_no: 2, review_status: 'in_review' } })
  const PREVIEW: LegalVersionPreview = {
    document_id: 'd-new',
    version_id: 'v-new-2',
    version_no: 2,
    review_status: 'in_review',
    against_version_id: 'v-new-1',
    diff: { added: [], changed: ['Điều 3 > Khoản 1-3'], removed: [] },
    ingest_report: { articles: 5, clauses: 3, warnings: ['split_oversized_units:2', 'ocr_transcribed:6'] },
    pending_relations: [],
    structure: {
      items: [
        chunk({ chunk_id: 's3', structure_path: 'Điều 3', status: 'staged' }),
        chunk({ chunk_id: 's5', status: 'staged' })
      ],
      page: 1,
      size: 10,
      total: 2
    }
  }

  it('duyệt bản mới: thấy Điều có sửa, cảnh báo nạp; công bố gửi phiên bản đang dùng để chống ghi đè', async () => {
    svc.get.mockImplementation(() => ok(PENDING))
    svc.preview.mockImplementation(() => ok(PREVIEW))
    svc.publish.mockImplementation(() => ok({}))
    renderPage('/legal?doc=d-new')
    await userEvent.click(await screen.findByRole('button', { name: 'Duyệt bản nháp' }))
    const dialog = await screen.findByRole('dialog', { name: /Duyệt phiên bản 2/ })
    expect(await within(dialog).findByText('Sửa (1)')).toBeInTheDocument()
    expect(within(dialog).getByText('Có 2 Điều/Khoản quá dài nên bị chia nhỏ.')).toBeInTheDocument()
    expect(within(dialog).getByText(/Văn bản là PDF scan: 6 trang được model chép lại từ ảnh/)).toBeInTheDocument()
    const article3 = within(dialog).getByText('Điều 3').closest('article') as HTMLElement
    expect(within(article3).getByText('Có sửa')).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Công bố' }))
    await waitFor(() => expect(svc.publish).toHaveBeenCalledWith('d-new', 'v-new-2', 'v-new-1'))
  })

  it('từ chối bắt buộc ghi lý do', async () => {
    svc.get.mockImplementation(() => ok(PENDING))
    svc.preview.mockImplementation(() => ok(PREVIEW))
    svc.reject.mockImplementation(() => ok({}))
    renderPage('/legal?doc=d-new')
    await userEvent.click(await screen.findByRole('button', { name: 'Duyệt bản nháp' }))
    const dialog = await screen.findByRole('dialog', { name: /Duyệt phiên bản 2/ })
    await within(dialog).findByText('Sửa (1)')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Từ chối' }))
    const confirm = within(dialog).getByRole('button', { name: 'Xác nhận từ chối' })
    expect(confirm).toBeDisabled()
    await userEvent.type(within(dialog).getByLabelText(/^Lý do từ chối/), 'Thiếu phụ lục')
    await userEvent.click(confirm)
    await waitFor(() => expect(svc.reject).toHaveBeenCalledWith('d-new', 'v-new-2', 'Thiếu phụ lục'))
  })

  it('ngừng dùng văn bản kèm lý do', async () => {
    svc.withdraw.mockImplementation(() => ok({}))
    renderPage('/legal?doc=d-new')
    await userEvent.click(await screen.findByRole('button', { name: 'Thao tác khác' }))
    await userEvent.click(screen.getByRole('menuitem', { name: 'Ngừng dùng' }))
    const dialog = screen.getByRole('dialog', { name: 'Ngừng dùng 69/2025/TT-BTC?' })
    await userEvent.type(within(dialog).getByLabelText(/^Lý do/), 'Đã có văn bản thay thế')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Ngừng dùng' }))
    await waitFor(() => expect(svc.withdraw).toHaveBeenCalledWith('d-new', 'Đã có văn bản thay thế'))
  })
})

describe('đề xuất bổ sung (spec 2026-11-20-web-search)', () => {
  const SUGGESTION = {
    id: 's1',
    document_number: '20/2026/TT-BTC',
    title: 'Thông tư 20/2026/TT-BTC về hóa đơn',
    url: 'https://vbpl.vn/a',
    domain: 'vbpl.vn',
    kind: 'official' as const,
    seen_count: 3,
    first_seen_at: '2026-11-18T00:00:00Z',
    last_seen_at: '2026-11-20T00:00:00Z',
    status: 'open' as const,
    handled_by: null,
    handled_at: null,
    note: null
  }

  beforeEach(() => {
    svc.suggestions.mockImplementation(() => ok({ items: [SUGGESTION], page: 1, size: 20, total: 1 }))
    svc.closeSuggestion.mockImplementation(() => ok({ ...SUGGESTION, status: 'ingested' }))
  })

  it('người duyệt mở tab, thấy đề xuất có link nguồn an toàn; Đã nạp gọi PATCH', async () => {
    renderPage()
    await userEvent.click(await screen.findByRole('tab', { name: /Đề xuất bổ sung/ }))
    expect(params().get('view')).toBe('suggestions')
    expect(await screen.findByText('20/2026/TT-BTC')).toBeInTheDocument()
    expect(svc.suggestions).toHaveBeenCalledWith('open', 1, 20)
    const link = screen.getByRole('link', { name: /Mở nguồn: vbpl.vn/ })
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    await userEvent.click(screen.getByRole('button', { name: 'Đã nạp' }))
    await waitFor(() => expect(svc.closeSuggestion).toHaveBeenCalledWith('s1', 'ingested', undefined))
  })

  it('bỏ qua kèm ghi chú không bắt buộc', async () => {
    renderPage('/legal?view=suggestions')
    await userEvent.click(await screen.findByRole('button', { name: 'Bỏ qua' }))
    const dialog = await screen.findByRole('dialog', { name: /Bỏ qua 20\/2026\/TT-BTC/ })
    const confirm = within(dialog).getByRole('button', { name: 'Bỏ qua' })
    expect(confirm).toBeEnabled()
    await userEvent.type(within(dialog).getByLabelText(/^Ghi chú/), 'không liên quan')
    await userEvent.click(confirm)
    await waitFor(() => expect(svc.closeSuggestion).toHaveBeenCalledWith('s1', 'dismissed', 'không liên quan'))
  })

  it('tải văn bản lên từ đề xuất: form điền sẵn số hiệu, tải xong đánh dấu đã nạp', async () => {
    svc.upload.mockImplementation(() => ok({ document_id: 'd-new', job_id: 'j', version_id: 'v2', status: 'queued' }))
    renderPage('/legal?view=suggestions')
    const table = (await screen.findByText('20/2026/TT-BTC')).closest('table') as HTMLElement
    await userEvent.click(within(table).getByRole('button', { name: 'Tải văn bản lên' }))
    const dialog = screen.getByRole('dialog', { name: 'Tải văn bản lên' })
    expect(within(dialog).getByLabelText(/^Số hiệu/)).toHaveValue('20/2026/TT-BTC')
    expect(within(dialog).getByLabelText(/^Tên văn bản/)).toHaveValue('Thông tư 20/2026/TT-BTC về hóa đơn')
    const file = new File(['x'], 'tt.docx', {
      type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    })
    await userEvent.upload(document.body.querySelector('input[type=file]') as HTMLInputElement, file)
    await userEvent.click(within(dialog).getByText('GTGT'))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tải lên' }))
    await waitFor(() => expect(svc.upload).toHaveBeenCalledTimes(1))
    expect(svc.upload.mock.calls[0][0]).toMatchObject({ document_number: '20/2026/TT-BTC' })
    await waitFor(() => expect(svc.closeSuggestion).toHaveBeenCalledWith('s1', 'ingested', 'Đã tải văn bản lên kho'))
  })

  it('vai trò khác không thấy tab, kể cả khi mở thẳng URL', async () => {
    auth.roles = ['ACCOUNTANT']
    renderPage('/legal?view=suggestions')
    expect(await screen.findByText('219/2013/TT-BTC')).toBeInTheDocument()
    expect(screen.queryByRole('tab', { name: /Đề xuất bổ sung/ })).toBeNull()
    expect(svc.suggestions).not.toHaveBeenCalled()
  })
})
