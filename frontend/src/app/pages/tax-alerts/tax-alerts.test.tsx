// Trang Cảnh báo thuế: mock tax-alert.service và tax-category.service; router thật để kiểm bộ lọc trên URL
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { AiJob, TaxAlert, TaxAlertListQuery, TaxScanResult } from '@/shared/types/tax-alert.type'
import TaxAlertsPage from './index'

const svc = vi.hoisted(() => ({
  list: vi.fn(),
  count: vi.fn(),
  get: vi.fn(),
  feedback: vi.fn(),
  scan: vi.fn(),
  getJob: vi.fn(),
  check: vi.fn()
}))

vi.mock('@/shared/services/tax-alert.service', () => ({ default: svc }))
vi.mock('@/shared/services/tax-category.service', () => ({
  default: {
    getList: () =>
      Promise.resolve({
        data: {
          data: {
            content: [
              { id: 1, name: 'VAT 10%', rate: 10, effectiveFrom: '2026-01-01', effectiveTo: null, description: null },
              { id: 2, name: 'VAT 5%', rate: 5, effectiveFrom: '2026-01-01', effectiveTo: null, description: null },
              { id: 3, name: 'VAT 8%', rate: 8, effectiveFrom: '2026-01-01', effectiveTo: null, description: null }
            ]
          }
        }
      })
  }
}))
// Hỏi job nhanh để test không phải chờ 2 s mỗi lượt
vi.mock('./tax-alert.constant', async (importOriginal) => ({
  ...(await importOriginal<typeof import('./tax-alert.constant')>()),
  SCAN_POLL_MS: 5
}))

const ok = <T,>(data: T) => Promise.resolve({ data })
const aiError = (status: number, code: string) =>
  Promise.reject(
    Object.assign(new Error(code), { isAxiosError: true, response: { status, data: { code, detail: 'english' } } })
  )

const alert = (over: Partial<TaxAlert> = {}): TaxAlert => ({
  id: 'a-rice',
  product_id: 11,
  product_name: 'Gạo ST25',
  category: 'Lương thực',
  current_tax_category_id: 1,
  current_rate: 10,
  current_treatment: 'TAXABLE',
  suggested_rate: 5,
  suggested_treatment: 'TAXABLE',
  suggested_tax_category_id: 2,
  severity: 'high',
  source: 'rule',
  rule_code: 'category_mapping',
  confidence: 1,
  reasoning: 'Nhóm hàng có thuế suất xác định trong bảng luật của kế toán.',
  legal_basis: [
    {
      document_number: '48/2024/QH15',
      structure_path: 'Điều 9 > Khoản 2',
      chunk_id: 'c-9-2',
      quote: 'Mức thuế suất 5% áp dụng đối với hàng hóa, dịch vụ sau đây'
    }
  ],
  status: 'open',
  job_id: 'j-1',
  first_detected_at: '2026-11-18T08:00:00Z',
  last_detected_at: '2026-11-19T08:00:00Z',
  resolved_at: null,
  ...over
})

const RICE = alert()
const SERVICE = alert({
  id: 'a-svc',
  product_id: 12,
  product_name: 'Dịch vụ lắp đặt',
  category: 'Dịch vụ',
  current_tax_category_id: null,
  current_rate: null,
  current_treatment: 'UNCLASSIFIED',
  suggested_rate: null,
  suggested_treatment: null,
  suggested_tax_category_id: null,
  severity: 'medium',
  source: 'llm',
  rule_code: null,
  legal_basis: []
})

const job = (over: Partial<AiJob<TaxScanResult>>): AiJob<TaxScanResult> => ({
  job_id: 'job-1',
  job_type: 'tax_scan',
  status: 'queued',
  progress: 0,
  result_summary: {},
  errors: [],
  created_at: '2026-11-19T08:00:00Z',
  updated_at: '2026-11-19T08:00:00Z',
  started_at: null,
  finished_at: null,
  ...over
})

let location = ''
const Where = () => {
  location = useLocation().search
  return null
}

const renderPage = (path = '/tax-alerts') =>
  render(
    <MemoryRouter initialEntries={[path]}>
      <ToastProvider>
        <ConfirmProvider>
          <Routes>
            <Route path='/tax-alerts' element={<TaxAlertsPage />} />
          </Routes>
          <Where />
        </ConfirmProvider>
      </ToastProvider>
    </MemoryRouter>
  )

const listCalls = () => svc.list.mock.calls.map(([q]) => q as TaxAlertListQuery)
const lastQuery = () => listCalls()[listCalls().length - 1]
const rowOf = async (name: string) => (await screen.findByRole('link', { name })).closest('tr') as HTMLElement

beforeEach(() => {
  vi.clearAllMocks()
  location = ''
  svc.list.mockImplementation((q: TaxAlertListQuery) =>
    ok({ items: q.status === 'open' ? [RICE, SERVICE] : [], page: 1, size: 20, total: q.status === 'open' ? 2 : 0 })
  )
  svc.count.mockImplementation((q: TaxAlertListQuery) => Promise.resolve(q.severity === 'high' ? 1 : 0))
  svc.get.mockImplementation((id: string) =>
    ok({ ...(id === RICE.id ? RICE : SERVICE), citations: [{ chunk_id: 'c-9-2', quote: 'Gạo, ngô, khoai...' }] })
  )
})

describe('danh sách', () => {
  it('mặc định xem cảnh báo chờ xử lý; hiện mức hiện tại → đề xuất, nguồn, link sản phẩm', async () => {
    renderPage()
    const row = await rowOf('Gạo ST25')
    expect(lastQuery()).toMatchObject({ status: 'open', page: 1 })
    expect(within(row).getByRole('link', { name: 'Gạo ST25' })).toHaveAttribute('href', '/products/11')
    expect(within(row).getByText('10% · Chịu thuế')).toBeInTheDocument()
    expect(within(row).getByText('5% · Chịu thuế')).toBeInTheDocument()
    expect(within(row).getByText('VAT 10% → VAT 5%')).toBeInTheDocument()
    expect(within(row).getByText('Luật cố định')).toBeInTheDocument()
    expect(within(row).getByText('Lệch bảng luật theo nhóm hàng')).toBeInTheDocument()
    const service = await rowOf('Dịch vụ lắp đặt')
    expect(within(service).getByText('AI đối chiếu luật')).toBeInTheDocument()
    expect(within(service).getByText('Chưa có đề xuất')).toBeInTheDocument()
    expect(await screen.findByRole('button', { name: 'Mức cao: 1 cảnh báo chờ xử lý' })).toBeInTheDocument()
  })

  it('lọc theo mức độ, trạng thái: ghi lên URL và gọi lại API', async () => {
    renderPage()
    await rowOf('Gạo ST25')
    await userEvent.selectOptions(screen.getByLabelText('Mức độ'), 'high')
    await waitFor(() => expect(lastQuery()).toMatchObject({ status: 'open', severity: 'high' }))
    expect(new URLSearchParams(location).get('severity')).toBe('high')

    await userEvent.selectOptions(screen.getByLabelText('Trạng thái'), 'dismissed')
    await waitFor(() => expect(lastQuery()).toMatchObject({ status: 'dismissed', severity: 'high' }))
    expect(await screen.findByText('Không có cảnh báo phù hợp')).toBeInTheDocument()
  })

  it('bấm dòng mở chi tiết: lý do, căn cứ pháp lý, câu trích dẫn', async () => {
    renderPage()
    await userEvent.click(within(await rowOf('Gạo ST25')).getByText('Lương thực'))
    const basis = await screen.findByRole('region', { name: 'Căn cứ pháp lý' })
    expect(within(basis).getByRole('link', { name: '48/2024/QH15 — Điều 9 > Khoản 2' })).toBeInTheDocument()
    expect(within(basis).getByText(/Mức thuế suất 5% áp dụng/)).toBeInTheDocument()
    const citations = screen.getByRole('region', { name: 'Trích dẫn' })
    expect(await within(citations).findByText(/Gạo, ngô, khoai/)).toBeInTheDocument()
    expect(svc.get).toHaveBeenCalledWith('a-rice')
  })
})

describe('trả lời cảnh báo', () => {
  const confirmRice = async () => {
    await userEvent.click(within(await rowOf('Gạo ST25')).getByRole('button', { name: 'Xác nhận' }))
    const dialog = await screen.findByRole('dialog', { name: /Đổi loại thuế của "Gạo ST25"/ })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Xác nhận' }))
  }

  it('xác nhận: Java đã đổi loại thuế → báo thành công và tải lại danh sách', async () => {
    svc.feedback.mockImplementation(() =>
      ok({ alert_id: 'a-rice', status: 'confirmed', apply: { product_id: 11, tax_category_id: 2 }, applied: true })
    )
    renderPage()
    await rowOf('Gạo ST25')
    const before = svc.list.mock.calls.length
    await confirmRice()
    await waitFor(() => expect(svc.feedback).toHaveBeenCalledWith('a-rice', { action: 'confirm' }))
    expect(await screen.findByText('Đã đổi loại thuế của sản phẩm')).toBeInTheDocument()
    await waitFor(() => expect(svc.list.mock.calls.length).toBeGreaterThan(before))
  })

  it('xác nhận nhưng Java không đổi được sản phẩm → cảnh báo kèm apply_error', async () => {
    svc.feedback.mockImplementation(() =>
      ok({
        alert_id: 'a-rice',
        status: 'confirmed',
        apply: { product_id: 11, tax_category_id: 2 },
        applied: false,
        apply_error: 'Loại thuế đã hết hiệu lực'
      })
    )
    renderPage()
    await confirmRice()
    expect(await screen.findByText('Đã ghi nhận nhưng chưa đổi được loại thuế của sản phẩm')).toBeInTheDocument()
    expect(screen.getByText('Loại thuế đã hết hiệu lực. Hãy sửa loại thuế của sản phẩm thủ công.')).toBeInTheDocument()
  })

  it('không có mức đề xuất thì nút Xác nhận bị khóa', async () => {
    renderPage()
    const row = await rowOf('Dịch vụ lắp đặt')
    expect(within(row).getByRole('button', { name: 'Xác nhận' })).toBeDisabled()
  })

  it('422 no_matching_tax_category hiện câu tiếng Việt', async () => {
    svc.feedback.mockImplementation(() => aiError(422, 'no_matching_tax_category'))
    renderPage()
    await confirmRice()
    expect(
      await screen.findByText(
        'Chưa có loại thuế nào khớp mức đề xuất. Hãy tạo loại thuế đó ở trang Mức thuế VAT hoặc chọn mức khác.'
      )
    ).toBeInTheDocument()
  })

  it('bỏ qua bắt buộc ghi lý do', async () => {
    svc.feedback.mockImplementation(() => ok({ alert_id: 'a-rice', status: 'dismissed', apply: null, applied: false }))
    renderPage()
    await userEvent.click(within(await rowOf('Gạo ST25')).getByRole('button', { name: 'Bỏ qua' }))
    const dialog = await screen.findByRole('dialog', { name: 'Bỏ qua cảnh báo' })
    const submit = within(dialog).getByRole('button', { name: 'Bỏ qua cảnh báo' })
    expect(submit).toBeDisabled()
    await userEvent.type(within(dialog).getByLabelText(/^Lý do/), '   ')
    expect(submit).toBeDisabled()
    await userEvent.type(within(dialog).getByLabelText(/^Lý do/), 'Gạo xuất khẩu theo hợp đồng')
    await userEvent.click(submit)
    await waitFor(() =>
      expect(svc.feedback).toHaveBeenCalledWith('a-rice', { action: 'dismiss', reason: 'Gạo xuất khẩu theo hợp đồng' })
    )
    expect(await screen.findByText('Đã bỏ qua cảnh báo')).toBeInTheDocument()
  })

  it('chọn mức khác gửi loại thuế đã chọn', async () => {
    svc.feedback.mockImplementation(() =>
      ok({ alert_id: 'a-svc', status: 'overridden', apply: { product_id: 12, tax_category_id: 3 }, applied: true })
    )
    renderPage()
    await userEvent.click(within(await rowOf('Dịch vụ lắp đặt')).getByRole('button', { name: 'Chọn mức khác' }))
    const dialog = await screen.findByRole('dialog', { name: 'Chọn mức thuế khác' })
    const submit = within(dialog).getByRole('button', { name: 'Đổi loại thuế' })
    expect(submit).toBeDisabled()
    await waitFor(() => expect(within(dialog).getByRole('option', { name: 'VAT 8% (8%)' })).toBeInTheDocument())
    await userEvent.selectOptions(within(dialog).getByLabelText(/^Loại thuế/), '3')
    await userEvent.click(submit)
    await waitFor(() =>
      expect(svc.feedback).toHaveBeenCalledWith('a-svc', { action: 'override', chosen_tax_category_id: 3 })
    )
    expect(await screen.findByText('Đã đổi loại thuế của sản phẩm')).toBeInTheDocument()
  })
})

describe('quét ngay', () => {
  it('xếp hàng → đang chạy → xong: hiện tóm tắt và tải lại danh sách', async () => {
    svc.scan.mockImplementation(() => ok({ job_id: 'job-1', status: 'queued' }))
    svc.getJob
      .mockImplementationOnce(() => ok(job({ status: 'queued' })))
      .mockImplementationOnce(() => ok(job({ status: 'running', progress: 40 })))
      .mockImplementation(() =>
        ok(
          job({
            status: 'done',
            progress: 100,
            result_summary: {
              scanned: 30,
              rule_ok: 25,
              model_evaluated: 5,
              model_ok: 3,
              alerts_created: 2,
              alerts_updated: 0,
              alerts_stale: 1,
              unsure: [],
              errors: [],
              summary: 'Đã quét 30 sản phẩm: 2 cảnh báo (1 mức cao, 1 mức trung bình).'
            }
          })
        )
      )
    renderPage()
    await rowOf('Gạo ST25')
    const before = svc.list.mock.calls.length
    await userEvent.click(screen.getByRole('button', { name: 'Quét ngay' }))
    expect(svc.scan).toHaveBeenCalledTimes(1)
    expect(
      await screen.findByText('Đã quét 30 sản phẩm: 2 cảnh báo (1 mức cao, 1 mức trung bình).')
    ).toBeInTheDocument()
    expect(screen.getByText('2 cảnh báo mới · 1 cảnh báo không còn đúng')).toBeInTheDocument()
    expect(svc.getJob).toHaveBeenCalledWith('job-1')
    expect(svc.getJob.mock.calls.length).toBeGreaterThanOrEqual(3)
    await waitFor(() => expect(svc.list.mock.calls.length).toBeGreaterThan(before))
  })

  it('máy chủ chưa bật quét thì báo rõ', async () => {
    svc.scan.mockImplementation(() => ok({ job_id: 'job-1', status: 'queued' }))
    svc.getJob.mockImplementation(() =>
      ok(job({ status: 'failed', errors: [{ code: 'HANDLER_NOT_IMPLEMENTED', message: 'No handler' }] }))
    )
    renderPage()
    await rowOf('Gạo ST25')
    await userEvent.click(screen.getByRole('button', { name: 'Quét ngay' }))
    expect(await screen.findByText('Máy chủ chưa bật quét thuế.')).toBeInTheDocument()
  })
})
