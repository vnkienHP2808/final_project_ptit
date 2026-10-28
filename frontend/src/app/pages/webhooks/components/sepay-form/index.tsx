import { Button, Card, DatePicker, Dropdown, Flex, Form, Input, InputNumber, Select, Tag } from 'antd'
import { ExperimentOutlined, SendOutlined } from '@ant-design/icons'
import dayjs from 'dayjs'
import {
  DEFAULT_WEBHOOK_FORM_VALUES,
  createDemoTxnId,
  type SePayConsoleFormValues,
  type SePayWebhookFormValues
} from '../../webhook.util'

interface WebhookPreset {
  key: string
  label: string
  values: Partial<SePayWebhookFormValues>
}

const PRESETS: WebhookPreset[] = [
  {
    key: 'matched',
    label: 'Khớp hóa đơn đủ tiền',
    values: {
      transferType: 'in',
      transferAmount: 250000,
      code: '',
      content: 'Thanh toan hoa don HD2026102200001'
    }
  },
  {
    key: 'mismatch',
    label: 'Lệch số tiền so với hóa đơn',
    values: {
      transferType: 'in',
      transferAmount: 100000,
      code: '',
      content: 'Thanh toan hoa don HD2026102200001'
    }
  },
  {
    key: 'unmatched',
    label: 'Không kèm mã hóa đơn',
    values: {
      transferType: 'in',
      transferAmount: 250000,
      code: '',
      content: 'Chuyen khoan khong kem ma don'
    }
  },
  {
    key: 'out',
    label: 'Tiền ra (backend bỏ qua)',
    values: {
      transferType: 'out',
      transferAmount: 250000,
      code: '',
      content: 'Chi tien cho nha cung cap'
    }
  }
]

interface SePayFormProps {
  isSending: boolean
  onSend: (values: SePayConsoleFormValues) => Promise<void>
}

const SePayForm = ({ isSending, onSend }: SePayFormProps) => {
  const [form] = Form.useForm<SePayConsoleFormValues>()

  const applyPreset = (key: string) => {
    const preset = PRESETS.find((item) => item.key === key)
    if (!preset) return

    form.setFieldsValue({
      ...DEFAULT_WEBHOOK_FORM_VALUES(),
      ...preset.values,
      id: createDemoTxnId(),
      transactionDate: dayjs()
    })
  }

  const handleReset = () => {
    form.resetFields()
    form.setFieldsValue({ id: createDemoTxnId(), transactionDate: dayjs() })
  }

  return (
    <Card
      className='!rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={8}>
          <Tag color='blue' className='!mr-0'>
            1
          </Tag>
          <span>Dữ liệu webhook</span>
        </Flex>
      }
      extra={
        <Dropdown
          menu={{
            items: PRESETS.map((preset) => ({ key: preset.key, label: preset.label })),
            onClick: ({ key }) => applyPreset(key)
          }}
          trigger={['click']}
          disabled={isSending}
        >
          <Button size='small' icon={<ExperimentOutlined />}>
            Mẫu thử
          </Button>
        </Dropdown>
      }
    >
      <Form<SePayConsoleFormValues>
        form={form}
        layout='vertical'
        initialValues={{ ...DEFAULT_WEBHOOK_FORM_VALUES(), secret: '' }}
        onFinish={(values) => void onSend(values)}
      >
        <Form.Item
          name='secret'
          label='Webhook secret'
          rules={[{ required: true, message: 'Nhập SEPAY_WEBHOOK_SECRET đang cấu hình ở backend' }]}
          extra='Secret chỉ dùng để ký HMAC ngay trong trình duyệt, không được lưu vào localStorage và không gửi kèm payload.'
        >
          <Input.Password placeholder='Nhập secret đang cấu hình ở backend' autoComplete='new-password' />
        </Form.Item>

        <div className='grid gap-x-4 sm:grid-cols-2'>
          <Form.Item
            name='id'
            label='Mã giao dịch SePay'
            rules={[{ required: true, message: 'Nhập mã giao dịch' }]}
            extra='Mỗi lần thử dùng id mới. id trùng sẽ bị coi là retry và không xử lý lại.'
          >
            <InputNumber min={1} precision={0} className='!w-full' placeholder='Ví dụ 1001' />
          </Form.Item>

          <Form.Item
            name='transferAmount'
            label='Số tiền'
            rules={[{ required: true, message: 'Nhập số tiền chuyển khoản' }]}
          >
            <InputNumber min={1} step={1000} precision={0} className='!w-full' addonAfter='đ' />
          </Form.Item>

          <Form.Item name='gateway' label='Ngân hàng'>
            <Input placeholder='Ví dụ VCB' maxLength={50} />
          </Form.Item>

          <Form.Item name='transferType' label='Loại giao dịch' rules={[{ required: true }]}>
            <Select
              options={[
                { value: 'in', label: 'Tiền vào (in) – được xử lý' },
                { value: 'out', label: 'Tiền ra (out) – backend bỏ qua' }
              ]}
            />
          </Form.Item>

          <Form.Item name='transactionDate' label='Thời điểm giao dịch'>
            <DatePicker showTime format='YYYY-MM-DD HH:mm:ss' className='!w-full' />
          </Form.Item>

          <Form.Item name='accountNumber' label='Số tài khoản nhận'>
            <Input placeholder='Ví dụ 190006123456' maxLength={50} />
          </Form.Item>

          <Form.Item
            name='code'
            label='Mã tham chiếu / mã đơn'
            extra='Nếu nhập, backend dùng thẳng mã này thay vì tách mã từ nội dung.'
          >
            <Input placeholder='Ví dụ HD2026102200001' maxLength={100} />
          </Form.Item>

          <Form.Item name='referenceCode' label='Mã tham chiếu ngân hàng'>
            <Input placeholder='Ví dụ VCB10220930015123' maxLength={100} />
          </Form.Item>

          <Form.Item
            name='content'
            label='Nội dung chuyển khoản'
            className='sm:col-span-2'
            extra='Mã hóa đơn hợp lệ có dạng HD + 13 chữ số, ví dụ HD2026102200001.'
          >
            <Input.TextArea rows={2} maxLength={500} showCount placeholder='Thanh toan hoa don HD2026102200001' />
          </Form.Item>

          <Form.Item name='description' label='Mô tả thêm' className='sm:col-span-2'>
            <Input.TextArea rows={2} maxLength={500} showCount placeholder='Giao dịch thu nghiem tu trinh duyet' />
          </Form.Item>
        </div>

        <Form.Item className='!mb-0'>
          <Flex justify='flex-end' gap={8}>
            <Button onClick={handleReset} disabled={isSending}>
              Đặt lại
            </Button>
            <Button type='primary' htmlType='submit' icon={<SendOutlined />} loading={isSending}>
              Gửi webhook
            </Button>
          </Flex>
        </Form.Item>
      </Form>
    </Card>
  )
}

export type { SePayFormProps }
export default SePayForm
