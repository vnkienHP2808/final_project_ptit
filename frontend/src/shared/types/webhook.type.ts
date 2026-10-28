// Khớp với SePayWebhookRequest / SePayResponse trong 14-webhooks-sepay.yaml
type SePayTransferType = 'in' | 'out'

interface SePayWebhookRequest {
  gateway?: string
  transactionDate?: string
  accountNumber?: string
  transferType?: SePayTransferType
  transferAmount: number
  code?: string
  content?: string
  referenceCode?: string
  id?: number | null
  description?: string
}

interface SePayWebhookResponse {
  success: boolean
}

export type { SePayTransferType, SePayWebhookRequest, SePayWebhookResponse }
