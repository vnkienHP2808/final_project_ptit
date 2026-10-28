import { useState } from 'react'
import { isAxiosError } from 'axios'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import sepayWebhookService from '@/shared/services/webhook.service'
import { getErrorMessage } from '@/shared/utils/error.util'
import {
  buildSePayCurlCommand,
  buildSePayWebhookPayload,
  createSePayTimestamp,
  signSePayPayload,
  type SePayConsoleFormValues
} from '../webhook.util'

interface SePayWebhookResult {
  ok: boolean
  status: number | null
  responseBody: string
  rawBody: string
  signature: string
  timestamp: string
  curlCommand: string
  durationMs: number
  errorMessage: string | null
}

// Body có thể rỗng hoặc là string thuần, chuẩn hóa để luôn hiển thị được trong panel kết quả
const stringifyBody = (body: unknown) => {
  if (body === undefined || body === null || body === '') return 'Không có nội dung trả về.'
  if (typeof body === 'string') return body
  return JSON.stringify(body, null, 2)
}

const useSePayWebhook = () => {
  const { showSuccess, showError } = useNotificationHook()
  const [isSending, setIsSending] = useState(false)
  const [result, setResult] = useState<SePayWebhookResult | null>(null)

  const send = async (values: SePayConsoleFormValues) => {
    setIsSending(true)
    setResult(null)

    const rawBody = JSON.stringify(buildSePayWebhookPayload(values))
    const timestamp = createSePayTimestamp()
    let signature = ''
    let curlCommand = ''
    let durationMs = 0

    try {
      signature = await signSePayPayload(values.secret, timestamp, rawBody)
      curlCommand = buildSePayCurlCommand(rawBody, signature, timestamp)

      const startedAt = performance.now()
      const response = await sepayWebhookService.send(rawBody, { signature, timestamp })
      durationMs = Math.round(performance.now() - startedAt)

      setResult({
        ok: true,
        status: response.status,
        responseBody: stringifyBody(response.data),
        rawBody,
        signature,
        timestamp,
        curlCommand,
        durationMs,
        errorMessage: null
      })
      showSuccess('Webhook đã được xử lý thành công')
    } catch (error) {
      // Lỗi ký HMAC (Web Crypto) cần hiện đúng hướng dẫn thay vì câu lỗi chung
      const message = error instanceof Error && !isAxiosError(error) ? error.message : getErrorMessage(error)

      setResult({
        ok: false,
        status: isAxiosError(error) ? (error.response?.status ?? null) : null,
        responseBody: isAxiosError(error) ? stringifyBody(error.response?.data) : 'Không có phản hồi từ máy chủ.',
        rawBody,
        signature,
        timestamp,
        curlCommand,
        durationMs,
        errorMessage: message
      })
      showError(message)
    } finally {
      setIsSending(false)
    }
  }

  return { isSending, result, send }
}

export type { SePayWebhookResult }
export default useSePayWebhook
