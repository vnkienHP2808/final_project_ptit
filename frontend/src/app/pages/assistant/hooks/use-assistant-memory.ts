import { useCallback, useEffect, useRef, useState } from 'react'
import aiService from '@/shared/services/ai.service'
import { describeAiError } from '@/shared/services/ai-errors'
import type { MemoryItem, MemoryOverview } from '@/shared/types/ai.type'

/**
 * "Trợ lý nhớ gì về tôi" (research 2026-11-17 §4.4): bộ nhớ riêng của tài khoản đang đăng nhập (xưng hô, sở thích,
 * thông tin, lần sửa). Lỗi tải thì coi như chưa có gì: không chặn việc hỏi đáp.
 */
export function useAssistantMemory() {
  const [overview, setOverview] = useState<MemoryOverview | null>(null)
  // Mục đã thấy: lần tải đầu chỉ ghi nhận, các lần sau mục mới là điều trợ lý vừa tự học (memory v2)
  const known = useRef<Set<string> | null>(null)

  /** Tải lại; trả về các mục mới xuất hiện kể từ lần tải trước (trừ xưng hô) */
  const reload = useCallback(async (): Promise<MemoryItem[]> => {
    try {
      const { data } = await aiService.getMemory()
      if (!data || typeof data !== 'object' || !Array.isArray(data.items)) return []
      setOverview(data)
      const first = known.current === null
      const fresh = first ? [] : data.items.filter((i) => !known.current!.has(i.id) && i.kind !== 'address')
      known.current = new Set(data.items.map((i) => i.id))
      return fresh
    } catch {
      // Bộ nhớ chưa sẵn sàng: giữ trạng thái cũ
      return []
    }
  }, [])

  useEffect(() => {
    void reload()
  }, [reload])

  /** Mỗi thao tác trả về câu báo lỗi, hoặc null khi xong */
  const run = async (action: () => Promise<unknown>): Promise<string | null> => {
    try {
      await action()
      await reload()
      return null
    } catch (error) {
      return describeAiError(error).message
    }
  }

  return {
    overview,
    reload,
    setEnabled: (enabled: boolean) => run(() => aiService.setMemoryEnabled(enabled)),
    edit: (id: string, content: string) => run(() => aiService.editMemory(id, content)),
    remove: (id: string) => run(() => aiService.deleteMemory(id)),
    clear: () => run(() => aiService.clearMemory())
  }
}

export type AssistantMemory = ReturnType<typeof useAssistantMemory>
