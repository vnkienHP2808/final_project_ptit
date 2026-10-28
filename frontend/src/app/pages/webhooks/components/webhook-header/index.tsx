import { Button, Flex, Tag, Typography } from 'antd'
import { ApiOutlined, BankOutlined } from '@ant-design/icons'

interface WebhookHeaderProps {
  onOpenBankTransactions: () => void
}

const WebhookHeader = ({ onOpenBankTransactions }: WebhookHeaderProps) => (
  <div className='flex flex-wrap items-start justify-between gap-4'>
    <Flex align='flex-start' gap={12} className='min-w-0'>
      <Flex
        align='center'
        justify='center'
        className='size-12 shrink-0 rounded-2xl bg-gradient-to-br from-sky-500 to-cyan-400 text-2xl text-white shadow-lg shadow-sky-200'
      >
        <ApiOutlined />
      </Flex>
      <div className='min-w-0'>
        <Flex align='center' gap={8} wrap='wrap'>
          <Typography.Title level={3} className='!mb-0'>
            Thử webhook SePay
          </Typography.Title>
          <Tag color='cyan' className='!mr-0'>
            HMAC-SHA256
          </Tag>
          <Tag color='geekblue' className='!mr-0'>
            Public endpoint
          </Tag>
        </Flex>
        <Typography.Paragraph className='!mt-1 !mb-0 max-w-2xl text-sm text-slate-500'>
          Ký và gửi webhook chuyển khoản trực tiếp từ trình duyệt để kiểm thử luồng đối soát hóa đơn, hoàn tiền và gắn
          mã đơn thủ công.
        </Typography.Paragraph>
      </div>
    </Flex>

    <Button icon={<BankOutlined />} onClick={onOpenBankTransactions}>
      Xem đối soát ngân hàng
    </Button>
  </div>
)

export type { WebhookHeaderProps }
export default WebhookHeader
