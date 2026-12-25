import productService, { IMPORT_CONFIRM_TIMEOUT_MS, IMPORT_PREVIEW_TIMEOUT_MS } from './product.service'
import http from './http.service'

vi.mock('./http.service', () => ({ default: { get: vi.fn(), post: vi.fn() } }))

const post = vi.mocked(http.post)

beforeEach(() => {
  vi.clearAllMocks()
})

// Xác nhận 500 dòng đo được 9,1 s (27/11, Java 8081), sát mức chờ mặc định 10 s của http. Hết giờ ở FE mà máy chủ
// vẫn chạy tiếp thì người dùng bấm lại. 60 s bằng proxy_read_timeout mặc định của nginx cho /api.
it('confirmImport waits long enough for a 500-row import instead of the default 10 s', async () => {
  post.mockResolvedValue({ data: {} } as never)
  await productService.confirmImport([])
  expect(IMPORT_CONFIRM_TIMEOUT_MS).toBe(60_000)
  expect(post).toHaveBeenCalledWith('/products/import-confirm', { products: [] }, { timeout: 60_000 })
})

it('xem trước lại gửi kèm cột đã chọn dạng JSON, lần đầu thì không', async () => {
  post.mockResolvedValue({ data: {} } as never)
  const file = new File(['x'], 'a.csv')
  await productService.previewImport(file)
  const first = post.mock.calls[0][1] as FormData
  expect(first.get('file')).toBe(file)
  expect(first.has('columns')).toBe(false)

  await productService.previewImport(file, { headerIndex: 1, columns: { NAME: 0, COST_PRICE: 3 } })
  const second = post.mock.calls[1][1] as FormData
  expect(JSON.parse(second.get('columns') as string)).toEqual({ headerIndex: 1, columns: { NAME: 0, COST_PRICE: 3 } })
})

// Java chờ AI ghép cột tới 15 s (Đợt 2), đọc file hoặc ảnh bằng AI tới 60 s (Đợt 3–4). FE chờ lâu hơn Java: AI chậm thì
// người dùng nhận câu báo của Java chứ không phải lỗi mạng của FE
it('previewImport chờ lâu hơn Java (60 s) để nhận câu báo của Java khi AI chậm', async () => {
  post.mockResolvedValue({ data: {} } as never)
  await productService.previewImport(new File(['x'], 'a.csv'))
  expect(IMPORT_PREVIEW_TIMEOUT_MS).toBe(75_000)
  expect(post.mock.calls[0][2]).toEqual({ headers: { 'Content-Type': undefined }, timeout: 75_000 })
})

it('checkImport gửi bản đã sửa tới import-check', async () => {
  post.mockResolvedValue({ data: {} } as never)
  await productService.checkImport([])
  expect(post).toHaveBeenCalledWith('/products/import-check', { products: [] }, { timeout: IMPORT_CONFIRM_TIMEOUT_MS })
})
