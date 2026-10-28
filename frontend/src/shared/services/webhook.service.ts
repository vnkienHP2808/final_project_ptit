import http from '@/shared/services/http.service'
import type { SePayWebhookResponse } from '@/shared/types/webhook.type'

interface SePaySignatureHeaders {
  signature: string
  timestamp: string
}

const sepayWebhookService = {
  // POST /webhooks/payments – public, xác thực HMAC-SHA256 trên raw body + timestamp
  send: (rawBody: string, { signature, timestamp }: SePaySignatureHeaders) =>
    http.postPublic<SePayWebhookResponse>('/webhooks/payments', rawBody, {
      headers: {
        'Content-Type': 'application/json',
        'X-SePay-Signature': signature,
        'X-SePay-Timestamp': timestamp
      }
    })
}

export default sepayWebhookService
