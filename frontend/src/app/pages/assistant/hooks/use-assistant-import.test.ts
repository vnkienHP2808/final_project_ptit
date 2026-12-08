// Đợt 5 (spec 2026-11-27-product-import §9): file đính kèm ở Trợ lý đọc qua cùng import-preview của trang Sản phẩm
import { act, renderHook, waitFor } from '@testing-library/react'
import type { ProductImportPreview } from '@/shared/types/product.type'
import { resetImportCards } from './import-card-store'
import { useAssistantImport } from './use-assistant-import'

const svc = vi.hoisted(() => ({ previewImport: vi.fn() }))
vi.mock('@/shared/services/product.service', () => ({ default: svc }))

const preview: ProductImportPreview = {
  products: [],
  errorRows: [],
  productCount: 2,
  variantCount: 3,
  errorCount: 0,
  columns: null,
  extracted: true
}
const reply = (data: unknown) => ({ data: { code: 200, message: 'OK', data } })
// Lỗi dạng axios để getErrorMessage lấy được câu tiếng Việt của backend
const apiError = (message: string) =>
  Promise.reject(
    Object.assign(new Error(message), { isAxiosError: true, response: { status: 400, data: { message } } })
  )
const deferred = () => {
  let resolve!: (value: unknown) => void
  const promise = new Promise((done) => {
    resolve = done
  })
  return { promise, resolve }
}

beforeEach(() => {
  vi.clearAllMocks()
  resetImportCards()
})

it('đổi tài khoản trong cùng tab: không thấy thẻ của người trước, kết quả về muộn của họ không vào thẻ người sau', async () => {
  const first = deferred()
  const second = deferred()
  svc.previewImport.mockImplementationOnce(() => first.promise).mockImplementationOnce(() => second.promise)
  const { result, rerender } = renderHook(({ owner }) => useAssistantImport('s1', owner), {
    initialProps: { owner: 7 }
  })
  act(() => result.current.attach(new File(['x'], 'cua-a.jpg'), 0))

  rerender({ owner: 8 })
  expect(result.current.cards).toEqual([])
  act(() => result.current.attach(new File(['y'], 'cua-b.jpg'), 0))
  await act(async () => first.resolve(reply(preview)))
  expect(result.current.cards.map((card) => [card.fileName, card.status])).toEqual([['cua-b.jpg', 'reading']])

  await act(async () => second.resolve(reply(preview)))
  expect(result.current.cards[0]).toMatchObject({ fileName: 'cua-b.jpg', status: 'done' })
  rerender({ owner: 7 })
  expect(result.current.cards).toEqual([])
})

it('xác nhận xong sau khi đã đổi sang cuộc trò chuyện khác: ghi đã nhập vào thẻ ở đúng cuộc của nó', async () => {
  svc.previewImport.mockImplementation(() => Promise.resolve(reply(preview)))
  const { result, rerender } = renderHook(({ sid }) => useAssistantImport(sid, 7), { initialProps: { sid: 's1' } })
  act(() => result.current.attach(new File(['x'], 'bang-gia.jpg'), 0))
  await waitFor(() => expect(result.current.cards[0]?.status).toBe('done'))
  const key = result.current.cards[0].key

  rerender({ sid: 's2' })
  act(() => result.current.markImported(key, true, 's1'))
  rerender({ sid: 's1' })
  expect(result.current.cards[0]).toMatchObject({ imported: true, confirmFailed: false })
})

it('đọc file qua import-preview; thẻ nhớ vị trí trong luồng, kết quả và lần đã xác nhận nhập', async () => {
  const pending = deferred()
  svc.previewImport.mockImplementation(() => pending.promise)
  const file = new File(['x'], 'bang-gia.jpg')
  const { result } = renderHook(() => useAssistantImport('s1'))

  act(() => result.current.attach(file, 4))
  expect(result.current.cards).toHaveLength(1)
  expect(result.current.cards[0]).toMatchObject({
    fileName: 'bang-gia.jpg',
    afterQuestions: 4,
    file,
    status: 'reading'
  })
  expect(result.current.cards[0].time).toMatch(/^\d{2}:\d{2}$/)
  expect(svc.previewImport).toHaveBeenCalledWith(file)

  await act(async () => pending.resolve(reply(preview)))
  expect(result.current.cards[0]).toMatchObject({ status: 'done', preview })

  act(() => result.current.markImported(result.current.cards[0].key, true))
  expect(result.current.cards[0].imported).toBe(true)
})

it('máy chủ báo lỗi thì thẻ giữ câu báo; Thử lại đọc lại đúng file đó', async () => {
  const message = 'Chưa đọc được file bằng AI, vui lòng thử lại sau hoặc dùng file Excel mẫu'
  svc.previewImport.mockImplementationOnce(() => apiError(message))
  svc.previewImport.mockImplementationOnce(() => Promise.resolve(reply(preview)))
  const file = new File(['x'], 'scan.pdf')
  const { result } = renderHook(() => useAssistantImport('s1'))

  act(() => result.current.attach(file, 0))
  await waitFor(() => expect(result.current.cards[0].status).toBe('error'))
  expect(result.current.cards[0].error).toBe(message)

  act(() => result.current.retry(result.current.cards[0]))
  await waitFor(() => expect(result.current.cards[0].status).toBe('done'))
  expect(result.current.cards[0].error).toBeUndefined()
  expect(svc.previewImport).toHaveBeenNthCalledWith(2, file)
})

it('mỗi cuộc trò chuyện giữ thẻ riêng; kết quả về muộn vào đúng cuộc của nó, quay lại thì thấy', async () => {
  const late = deferred()
  svc.previewImport.mockImplementation(() => late.promise)
  const { result, rerender } = renderHook(({ sid }) => useAssistantImport(sid), { initialProps: { sid: 's1' } })
  act(() => result.current.attach(new File(['x'], 'a.png'), 0))

  rerender({ sid: 's2' })
  expect(result.current.cards).toEqual([])
  await act(async () => late.resolve(reply(preview)))
  expect(result.current.cards).toEqual([])

  rerender({ sid: 's1' })
  expect(result.current.cards).toHaveLength(1)
  expect(result.current.cards[0]).toMatchObject({ fileName: 'a.png', status: 'done', preview })
})
