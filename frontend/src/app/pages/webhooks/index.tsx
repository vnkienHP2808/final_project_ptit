import { Alert } from 'antd'
import { useNavigate } from 'react-router-dom'
import SePayForm from './components/sepay-form'
import WebhookGuide from './components/webhook-guide'
import WebhookHeader from './components/webhook-header'
import WebhookResult from './components/webhook-result'
import useSePayWebhook from './hooks/use-sepay-webhook'

const WebhooksPage = () => {
  const navigate = useNavigate()
  const { isSending, result, send } = useSePayWebhook()

  return (
    <div className='mx-auto flex max-w-5xl flex-col gap-5'>
      <WebhookHeader onOpenBankTransactions={() => navigate('/bank-transactions')} />

      <Alert
        type='info'
        showIcon
        message='Webhook được gửi thẳng từ trình duyệt'
        description='Trang dùng để kiểm thử luồng xác thực HMAC và đối soát chuyển khoản. Secret không được lưu lại; token đăng nhập không được gửi kèm vì đây là endpoint công khai.'
      />

      <SePayForm isSending={isSending} onSend={send} />
      <WebhookResult result={result} />
      <WebhookGuide />
    </div>
  )
}

export default WebhooksPage
