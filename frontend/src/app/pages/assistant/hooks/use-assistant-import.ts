import { useSyncExternalStore } from 'react'
import productService from '@/shared/services/product.service'
import type { ProductImportPreview } from '@/shared/types/product.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { clock, nextLocalKey } from '../assistant.util'
import { importCardStore } from './import-card-store'

/**
 * Một file danh sách hàng đính kèm ở ô chat (Đợt 5, spec 2026-11-27-product-import §9). Chỉ nằm ở FE: không gửi vào graph
 * hỏi đáp thuế, không lưu vào phiên. Giữ theo từng cuộc trò chuyện (import-card-store), tải lại trang là mất (file không
 * được lưu ở đâu).
 */
export interface ImportCard {
  key: string
  fileName: string
  /** HH:mm */
  time: string
  /** Số câu hỏi đã có lúc đính kèm: thẻ đứng trước câu hỏi kế tiếp (interleave) */
  afterQuestions: number
  file: File
  status: 'reading' | 'done' | 'error'
  preview?: ProductImportPreview
  error?: string
  /** Đã bấm Xác nhận nhập trong hộp thoại mở từ thẻ này: mở lại thì phải Xem trước lại */
  imported?: boolean
  /** Lần xác nhận đó bị lỗi (Java từ chối, hết giờ, mất mạng): chưa chắc đã tạo sản phẩm */
  confirmFailed?: boolean
}

/**
 * Đọc file đính kèm qua cùng POST /products/import-preview của trang Sản phẩm; thẻ giữ theo cuộc trò chuyện.
 * owner: userId của người đang đăng nhập; đổi tài khoản trong cùng tab thì không thấy thẻ của người trước.
 */
export function useAssistantImport(sessionId: string, owner: number | null = null) {
  const cards = useSyncExternalStore(importCardStore.subscribe, () => importCardStore.get(owner, sessionId))

  // sessionId và owner lấy lúc gọi: kết quả về muộn sau khi đổi cuộc trò chuyện vẫn vào đúng cuộc của nó
  const patch = (sid: string, key: string, change: Partial<ImportCard>) =>
    importCardStore.update(owner, sid, (list) => list.map((card) => (card.key === key ? { ...card, ...change } : card)))

  const read = async (sid: string, key: string, file: File) => {
    patch(sid, key, { status: 'reading', error: undefined })
    try {
      const response = await productService.previewImport(file)
      patch(sid, key, { status: 'done', preview: response.data.data })
    } catch (error) {
      patch(sid, key, { status: 'error', error: getErrorMessage(error) })
    }
  }

  /** afterQuestions: số câu hỏi đang có trong luồng chat */
  const attach = (file: File, afterQuestions: number) => {
    const key = nextLocalKey('import')
    importCardStore.add(owner, sessionId, {
      key,
      fileName: file.name,
      time: clock(new Date()),
      afterQuestions,
      file,
      status: 'reading'
    })
    void read(sessionId, key, file)
  }

  const retry = (card: ImportCard) => void read(sessionId, card.key, card.file)
  /**
   * confirmed: Java đã trả kết quả xác nhận; false: lần xác nhận bị lỗi. sid: cuộc trò chuyện của thẻ lúc mở hộp thoại
   * (bấm Back đổi cuộc khi hộp thoại đang mở thì cuộc đang xem đã khác)
   */
  const markImported = (key: string, confirmed: boolean, sid: string = sessionId) =>
    patch(sid, key, { imported: true, confirmFailed: !confirmed })

  return { cards, attach, retry, markImported }
}
