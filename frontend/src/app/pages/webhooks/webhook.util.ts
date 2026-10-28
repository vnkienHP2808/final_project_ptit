import dayjs, { type Dayjs } from 'dayjs'
import type { SePayTransferType, SePayWebhookRequest } from '@/shared/types/webhook.type'

interface SePayWebhookFormValues {
  id: number
  gateway?: string
  transactionDate?: Dayjs
  accountNumber?: string
  transferType: SePayTransferType
  transferAmount: number
  code?: string
  content?: string
  referenceCode?: string
  description?: string
}

// Secret chỉ nằm trong form để ký tại chỗ, không nằm trong payload gửi đi
interface SePayConsoleFormValues extends SePayWebhookFormValues {
  secret: string
}

// Tạo payload đúng các field của SePay, bỏ field để trống để body gọn và dễ đọc
const buildSePayWebhookPayload = (values: SePayWebhookFormValues): SePayWebhookRequest => {
  const payload: SePayWebhookRequest = {
    id: Number(values.id),
    transferType: values.transferType,
    transferAmount: Number(values.transferAmount)
  }

  const optionalFields: Array<
    keyof Pick<SePayWebhookRequest, 'gateway' | 'accountNumber' | 'code' | 'content' | 'referenceCode' | 'description'>
  > = ['gateway', 'accountNumber', 'code', 'content', 'referenceCode', 'description']

  optionalFields.forEach((field) => {
    const rawValue = values[field]
    const trimmed = rawValue?.trim()
    if (trimmed) payload[field] = trimmed
  })

  if (values.transactionDate) {
    payload.transactionDate = values.transactionDate.format('YYYY-MM-DD HH:mm:ss')
  }

  return payload
}

// Unix timestamp tính bằng giây; backend từ chối nếu lệch quá 300 giây
const createSePayTimestamp = () => Math.floor(Date.now() / 1000).toString()

// id giao dịch demo phải mới mỗi lần gửi, nếu trùng backend coi là retry và bỏ qua xử lý
const createDemoTxnId = () => Number(String(Date.now()).slice(-9))

// Input ký = "{timestamp}.{raw_body}", thuật toán HMAC-SHA256, secret là SEPAY_WEBHOOK_SECRET
const signSePayPayload = async (secret: string, timestamp: string, rawBody: string) => {
  if (!globalThis.crypto?.subtle) {
    throw new Error('Trình duyệt không hỗ trợ Web Crypto. Hãy mở trang qua HTTPS hoặc localhost.')
  }

  const encoder = new TextEncoder()
  const key = await crypto.subtle.importKey('raw', encoder.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, [
    'sign'
  ])
  const signature = await crypto.subtle.sign('HMAC', key, encoder.encode(`${timestamp}.${rawBody}`))

  return Array.from(new Uint8Array(signature))
    .map((byte) => byte.toString(16).padStart(2, '0'))
    .join('')
}

const SEPAY_WEBHOOK_ENDPOINT = `${import.meta.env.VITE_BACKEND_URL}/webhooks/payments`

// Bọc giá trị trong nháy đơn an toàn cho shell, kể cả khi nội dung có dấu nháy đơn
const shellQuote = (value: string) => `'${value.replace(/'/g, "'\\''")}'`

const buildSePayCurlCommand = (rawBody: string, signature: string, timestamp: string) =>
  [
    `curl -X POST ${shellQuote(SEPAY_WEBHOOK_ENDPOINT)} \\`,
    `  -H 'Content-Type: application/json' \\`,
    `  -H ${shellQuote(`X-SePay-Signature: ${signature}`)} \\`,
    `  -H ${shellQuote(`X-SePay-Timestamp: ${timestamp}`)} \\`,
    `  -d ${shellQuote(rawBody)}`
  ].join('\n')

const DEFAULT_WEBHOOK_FORM_VALUES = (): SePayWebhookFormValues => ({
  id: createDemoTxnId(),
  gateway: 'VCB',
  transactionDate: dayjs(),
  accountNumber: '190006123456',
  transferType: 'in',
  transferAmount: 250000,
  code: '',
  content: 'Thanh toan hoa don HD2026102200001',
  referenceCode: 'VCB10220930015123',
  description: 'Giao dich thu nghiem tu trinh duyet'
})

export {
  SEPAY_WEBHOOK_ENDPOINT,
  buildSePayWebhookPayload,
  buildSePayCurlCommand,
  createDemoTxnId,
  createSePayTimestamp,
  signSePayPayload,
  DEFAULT_WEBHOOK_FORM_VALUES
}
export type { SePayConsoleFormValues, SePayWebhookFormValues }
