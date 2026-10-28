import { Alert, Card, Descriptions, Flex, Steps, Tag, Typography } from 'antd'
import { SafetyCertificateOutlined } from '@ant-design/icons'
import { SEPAY_WEBHOOK_ENDPOINT } from '../../webhook.util'

const WebhookGuide = () => (
  <Card
    className='!rounded-2xl !border-slate-200/80 !shadow-sm'
    title={
      <Flex align='center' gap={8}>
        <Tag color='cyan' className='!mr-0'>
          3
        </Tag>
        <span>Hướng dẫn &amp; lưu ý</span>
      </Flex>
    }
  >
    <Descriptions
      size='small'
      bordered
      column={1}
      items={[
        {
          key: 'endpoint',
          label: 'Endpoint',
          children: (
            <Typography.Text code copyable={{ text: SEPAY_WEBHOOK_ENDPOINT }} className='break-all'>
              POST {SEPAY_WEBHOOK_ENDPOINT}
            </Typography.Text>
          )
        },
        {
          key: 'auth',
          label: 'Xác thực',
          children: 'Public – không gửi Bearer token, chỉ kiểm tra HMAC'
        },
        {
          key: 'headers',
          label: 'Header bắt buộc',
          children: (
            <div className='space-y-1'>
              <div>
                <Typography.Text code>X-SePay-Signature</Typography.Text> – chữ ký hex, chấp nhận tiền tố{' '}
                <Typography.Text code>sha256=</Typography.Text>
              </div>
              <div>
                <Typography.Text code>X-SePay-Timestamp</Typography.Text> – Unix timestamp tính bằng giây
              </div>
            </div>
          )
        },
        {
          key: 'signing',
          label: 'Nội dung ký',
          children: (
            <Typography.Text code className='break-all'>
              HMAC-SHA256(&quot;timestamp.rawBody&quot;, SEPAY_WEBHOOK_SECRET)
            </Typography.Text>
          )
        },
        {
          key: 'replay',
          label: 'Chống replay',
          children: 'Timestamp lệch quá 300 giây so với giờ server sẽ bị từ chối (401)'
        },
        {
          key: 'response',
          label: 'Phản hồi thành công',
          children: (
            <Typography.Text code copyable>
              {'{ "success": true }'}
            </Typography.Text>
          )
        }
      ]}
    />

    <Steps
      className='!mt-5'
      direction='vertical'
      size='small'
      current={5}
      items={[
        {
          title: 'Nhập đúng webhook secret',
          description:
            'Secret phải khớp cấu hình sepay.webhook-secret (biến môi trường SEPAY_WEBHOOK_SECRET) của backend. Trang chỉ giữ secret trong bộ nhớ trình duyệt, không lưu lại.'
        },
        {
          title: 'Chuẩn bị payload',
          description:
            'id giao dịch là bắt buộc và phải mới để tránh bị coi là retry; transferAmount phải lớn hơn 0. Chỉ giao dịch transferType = in mới được xử lý, out sẽ được bỏ qua.'
        },
        {
          title: 'Ký và gửi',
          description:
            'Trình duyệt tạo timestamp hiện tại, ký HMAC-SHA256 trên chuỗi timestamp + "." + raw body rồi gửi kèm hai header. Backend đọc raw body gốc để kiểm tra chữ ký.'
        },
        {
          title: 'Đối soát kết quả',
          description:
            'HTTP 200 nghĩa là webhook đã được xử lý, kể cả khi không tìm thấy hóa đơn. Mở Đối soát ngân hàng để xem giao dịch ở trạng thái MATCHED, AMOUNT_MISMATCH, NEEDS_REFUND hay UNMATCHED.'
        },
        {
          title: 'Mã hóa đơn',
          description:
            'Backend ưu tiên code nếu có; nếu không sẽ tìm mã dạng HD + 13 chữ số trong content. Chỉ hóa đơn DRAFT mới được tự động xác nhận khi số tiền khớp chính xác.'
        }
      ]}
    />

    <Alert
      className='!mt-5'
      type='warning'
      showIcon
      icon={<SafetyCertificateOutlined />}
      message='Chỉ dùng cho kiểm thử'
      description='Gửi webhook thật sẽ tạo giao dịch ngân hàng và có thể hoàn tất hóa đơn nháp. Chỉ thử với dữ liệu test, không dùng secret production trên máy dùng chung.'
    />
  </Card>
)

export default WebhookGuide
