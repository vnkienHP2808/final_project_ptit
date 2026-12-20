import { useCallback, useEffect, useRef, useState } from 'react'
import aiService from '@/shared/services/ai.service'
import { describeAiError } from '@/shared/services/ai-errors'
import type { ChatFile } from '@/shared/types/ai.type'

const MAX_CHAT_FILES = 3
const READ_SLOW = 'Đọc file quá lâu. Hãy thử lại.'

interface FileChip {
  key: string
  name: string
  status: 'reading' | 'ready' | 'error'
  id?: string
  pages?: number | null
  error?: string
  /** File gốc vừa chọn trong lần mở trang này: chỉ khi còn nó mới "Nhập thành sản phẩm" được */
  file?: File
}

let seq = 0
const localKey = () => `file-${++seq}`

function uploadProblem(error: unknown): string {
  const info = describeAiError(error)
  // câu "đang xử lý lâu" của describeAiError nói về câu hỏi, chip cần nói về file
  return info.kind === 'timeout' ? READ_SLOW : info.message
}

/** File đính kèm để hỏi của một cuộc trò chuyện: AI đọc một lần, mỗi câu hỏi gửi id của các file đã đọc xong */
function useChatFiles(sessionId: string) {
  const [chips, setChips] = useState<FileChip[]>([])
  const chipsRef = useRef(chips)
  chipsRef.current = chips
  const sessionRef = useRef(sessionId)
  useEffect(() => {
    sessionRef.current = sessionId
    setChips([])
  }, [sessionId])

  const patch = (key: string, values: Partial<FileChip>) =>
    setChips((list) => list.map((chip) => (chip.key === key ? { ...chip, ...values } : chip)))

  const attach = useCallback(async (file: File) => {
    const sid = sessionRef.current
    const key = localKey()
    setChips((list) => [...list, { key, name: file.name, status: 'reading', file }])
    try {
      const { data } = await aiService.uploadChatFile(sid, file)
      if (sessionRef.current === sid) patch(key, { status: 'ready', id: data.id, pages: data.pages })
    } catch (error) {
      if (sessionRef.current === sid) patch(key, { status: 'error', error: uploadProblem(error) })
    }
  }, [])

  const remove = useCallback(async (key: string) => {
    const sid = sessionRef.current
    const target = chipsRef.current.find((chip) => chip.key === key)
    setChips((list) => list.filter((chip) => chip.key !== key))
    if (target?.status === 'ready' && target.id) {
      // đã mất trên AI (404) thì cũng là đã gỡ
      await aiService.deleteChatFile(sid, target.id).catch(() => undefined)
    }
  }, [])

  /** Dựng chip từ lịch sử (mở lại cuộc cũ, hoặc tải lại khi AI báo file đã mất); giữ file gốc của chip còn đó */
  const restore = useCallback((files: ChatFile[]) => {
    setChips((list) => [
      ...files.map((f) => ({
        key: f.id,
        name: f.name,
        status: 'ready' as const,
        id: f.id,
        pages: f.pages,
        file: list.find((chip) => chip.id === f.id)?.file
      })),
      ...list.filter((chip) => chip.status === 'reading')
    ])
  }, [])

  const readyIds = chips.filter((c) => c.status === 'ready' && c.id).map((c) => c.id as string)
  return {
    chips,
    attach,
    remove,
    restore,
    readyIds,
    full: chips.filter((c) => c.status !== 'error').length >= MAX_CHAT_FILES,
    reading: chips.some((c) => c.status === 'reading')
  }
}

export { MAX_CHAT_FILES, useChatFiles, type FileChip }
