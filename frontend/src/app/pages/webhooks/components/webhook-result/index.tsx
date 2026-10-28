import { Alert, Button, Card, Descriptions, Empty, Flex, Tabs, Tag, Typography } from 'antd'
import { CopyOutlined } from '@ant-design/icons'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import type { SePayWebhookResult } from '../../hooks/use-sepay-webhook'

const getErrorHint = (status: number | null) => {
  if (status === 401) {
    return '401 thường do secret sai, timestamp lệch quá 300 giây hoặc backend chưa cấu hình SEPAY_WEBHOOK_SECRET.'
  }
  if (status === 400) {
    return 'Kiểm tra body JSON, id giao dịch và số tiền trước khi gửi lại.'
  }
  return null
}

interface CodeBlockProps {
  text: string
  label: string
  emptyText?: string
}

const CodeBlock = ({ text, label, emptyText = 'Không có nội dung để hiển thị.' }: CodeBlockProps) => {
  const { showSuccess, showError } = useNotificationHook()

  const handleCopy = async () => {
    if (!navigator.clipboard) {
      showError('Trình duyệt không hỗ trợ sao chép tự động')
      return
    }

    try {
      await navigator.clipboard.writeText(text)
      showSuccess(`Đã sao chép ${label}`)
    } catch {
      showError('Không sao chép được, hãy chọn nội dung và sao chép thủ công')
    }
  }

  return (
    <div className='space-y-2'>
      <Flex justify='flex-end'>
        <Button size='small' icon={<CopyOutlined />} onClick={handleCopy} disabled={!text}>
          {`Sao chép ${label}`}
        </Button>
      </Flex>
      {text ? (
        <pre className='max-h-80 overflow-auto rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs leading-relaxed break-all whitespace-pre-wrap text-slate-700'>
          {text}
        </pre>
      ) : (
        <Alert type='info' showIcon message={emptyText} />
      )}
    </div>
  )
}

interface WebhookResultProps {
  result: SePayWebhookResult | null
}

const WebhookResult = ({ result }: WebhookResultProps) => {
  if (!result) {
    return (
      <Card
        className='!rounded-2xl !border-slate-200/80 !shadow-sm'
        title={
          <Flex align='center' gap={8}>
            <Tag color='purple' className='!mr-0'>
              2
            </Tag>
            <span>Kết quả</span>
          </Flex>
        }
      >
        <Empty
          image={Empty.PRESENTED_IMAGE_SIMPLE}
          description={
            <div className='flex flex-col gap-1'>
              <span className='text-slate-500'>Chưa gửi webhook nào</span>
              <span className='text-xs text-slate-400'>
                Nhập secret và payload, sau đó bấm “Gửi webhook” để xem phản hồi và chữ ký đã dùng.
              </span>
            </div>
          }
        />
      </Card>
    )
  }

  const hint = getErrorHint(result.status)

  return (
    <Card
      className='!rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={8}>
          <Tag color='purple' className='!mr-0'>
            2
          </Tag>
          <span>Kết quả</span>
          <Tag color={result.ok ? 'green' : 'red'} className='!mr-0'>
            {result.ok ? 'Xử lý thành công' : 'Thất bại'}
          </Tag>
        </Flex>
      }
    >
      <Alert
        type={result.ok ? 'success' : 'error'}
        showIcon
        message={result.ok ? 'Webhook đã được xử lý' : 'Gửi webhook thất bại'}
        description={
          result.ok ? (
            <div>
              HTTP 200 chỉ xác nhận backend đã xử lý webhook. Mở Đối soát ngân hàng để xem giao dịch được khớp, bị lệch
              tiền hay cần hoàn tiền.
              <div className='mt-1 text-xs'>Muốn thử giao dịch mới, bấm “Đặt lại” để sinh id mới.</div>
            </div>
          ) : (
            <div>
              <div>{result.errorMessage}</div>
              {hint && <div className='mt-1 text-xs'>{hint}</div>}
            </div>
          )
        }
        className='!mb-4'
      />

      <Descriptions
        size='small'
        column={{ xs: 1, sm: 2 }}
        items={[
          {
            key: 'status',
            label: 'HTTP status',
            children: result.status ? (
              <Tag color={result.ok ? 'green' : 'red'}>{result.status}</Tag>
            ) : (
              <Typography.Text type='secondary'>Không có phản hồi</Typography.Text>
            )
          },
          {
            key: 'duration',
            label: 'Thời gian xử lý',
            children: `${result.durationMs} ms`
          },
          {
            key: 'timestamp',
            label: 'Timestamp',
            children: (
              <Typography.Text code copyable={{ text: result.timestamp }}>
                {result.timestamp}
              </Typography.Text>
            )
          },
          {
            key: 'signature',
            label: 'Chữ ký HMAC',
            span: 2,
            children: result.signature ? (
              <Typography.Text code copyable={{ text: result.signature }} className='break-all'>
                {result.signature}
              </Typography.Text>
            ) : (
              <Typography.Text type='secondary'>Chưa tạo được chữ ký</Typography.Text>
            )
          }
        ]}
      />

      <Tabs
        className='!mt-4'
        items={[
          {
            key: 'response',
            label: 'Phản hồi',
            children: <CodeBlock text={result.responseBody} label='phản hồi' />
          },
          {
            key: 'request',
            label: 'Request body',
            children: <CodeBlock text={result.rawBody} label='request body' />
          },
          {
            key: 'curl',
            label: 'cURL',
            children: (
              <CodeBlock
                text={result.curlCommand}
                label='lệnh cURL'
                emptyText='Chưa có chữ ký nên chưa tạo được lệnh cURL. Kiểm tra secret và thử lại.'
              />
            )
          }
        ]}
      />
    </Card>
  )
}

export default WebhookResult
