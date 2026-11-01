import { useCallback, useState } from 'react'
import type { ChatCompanyContext } from '@/shared/types/ai.type'

const STORAGE_KEY = 'assistant-company-context'

const read = (): ChatCompanyContext => {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return {}
    const parsed: unknown = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object') return {}
    const { business_type, industry } = parsed as Record<string, unknown>
    return {
      business_type: typeof business_type === 'string' ? business_type : null,
      industry: typeof industry === 'string' ? industry : null
    }
  } catch {
    return {}
  }
}

/**
 * Loại hình doanh nghiệp và ngành nghề gửi kèm câu hỏi (company_context).
 * Hồ sơ Doanh nghiệp của platform chưa có hai trường này nên người dùng tự đặt; nhớ trong trình duyệt
 * để trang Trợ lý và panel phải dùng chung.
 */
export function useCompanyContext() {
  const [context, setContext] = useState<ChatCompanyContext>(read)
  const update = useCallback((next: ChatCompanyContext) => {
    setContext(next)
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
    } catch {
      // Không lưu được thì chỉ giữ trong lần mở trang này
    }
  }, [])
  return { context, update }
}
