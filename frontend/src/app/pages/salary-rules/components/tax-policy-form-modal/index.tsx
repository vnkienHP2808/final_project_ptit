import { useEffect } from 'react'
import { App, Button, Col, DatePicker, Flex, Form, Input, InputNumber, Modal, Row, Typography } from 'antd'
import { DeleteOutlined, InfoCircleOutlined, PlusOutlined } from '@ant-design/icons'
import dayjs, { type Dayjs } from 'dayjs'
import type { CreateTaxPolicyRequest, TaxBracketRequest, TaxPolicy } from '@/shared/types/tax-policy.type'

interface TaxPolicyFormModalProps {
  open: boolean
  policy: TaxPolicy | null
  onCancel: () => void
  onSubmit: (payload: CreateTaxPolicyRequest, id?: number) => Promise<boolean>
}

interface TaxBracketFormValue {
  lowerBound: number | null
  upperBound: number | null
  rate: number | null
}

interface TaxPolicyFormValues {
  name: string
  effectiveFrom: Dayjs
  effectiveTo?: Dayjs | null
  description?: string
  brackets: TaxBracketFormValue[]
}

const DEFAULT_BRACKETS: TaxBracketFormValue[] = [{ lowerBound: 0, upperBound: null, rate: 5 }]

const toFormValues = (policy: TaxPolicy | null): TaxPolicyFormValues => {
  if (!policy) {
    return {
      name: '',
      effectiveFrom: dayjs(),
      effectiveTo: null,
      description: '',
      brackets: DEFAULT_BRACKETS.map((bracket) => ({ ...bracket }))
    }
  }

  return {
    name: policy.name,
    effectiveFrom: dayjs(policy.effectiveFrom),
    effectiveTo: policy.effectiveTo ? dayjs(policy.effectiveTo) : null,
    description: policy.description ?? '',
    brackets: policy.brackets
      .slice()
      .sort((a, b) => a.bracketOrder - b.bracketOrder)
      .map((bracket) => ({
        lowerBound: Number(bracket.lowerBound),
        upperBound: bracket.upperBound == null ? null : Number(bracket.upperBound),
        rate: Number(bracket.rate) * 100
      }))
  }
}

const formatThousands = (value: number | string | undefined) => {
  if (value === null || value === undefined || value === '') return ''
  return `${value}`.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
}

const parseThousands = (value: string | undefined) => {
  if (!value) return 0
  return Number(value.replace(/\./g, ''))
}

const formatOptionalThousands = (value: number | string | undefined) => (value ? formatThousands(value) : '')

const validateBrackets = (brackets: TaxBracketFormValue[]): TaxBracketRequest[] => {
  if (!brackets || brackets.length === 0) {
    throw new Error('Biểu thuế phải có ít nhất một bậc')
  }

  const normalized = brackets
    .map((bracket, index) => {
      if (bracket.lowerBound == null || bracket.rate == null) {
        throw new Error(`Bậc ${index + 1}: giới hạn dưới và thuế suất không được để trống`)
      }

      const lowerBound = Number(bracket.lowerBound)
      // InputNumber trả về 0 khi người dùng xóa trắng ô "Đến"; quy ước 0 là không giới hạn.
      const upperBound = bracket.upperBound == null || bracket.upperBound === 0 ? null : Number(bracket.upperBound)

      if (upperBound != null && upperBound <= lowerBound) {
        throw new Error(`Bậc ${index + 1}: giới hạn trên phải lớn hơn giới hạn dưới`)
      }
      if (bracket.rate < 0 || bracket.rate > 100) {
        throw new Error(`Bậc ${index + 1}: thuế suất phải nằm trong khoảng 0–100%`)
      }
      return {
        lowerBound,
        upperBound,
        rate: Number(bracket.rate) / 100
      }
    })
    .sort((a, b) => a.lowerBound - b.lowerBound)

  if (normalized[0].lowerBound !== 0) {
    throw new Error('Bậc đầu tiên phải bắt đầu từ 0')
  }

  normalized.forEach((bracket, index) => {
    const isLast = index === normalized.length - 1
    if (!isLast && bracket.upperBound == null) {
      throw new Error(`Bậc ${index + 1}: chỉ bậc cuối cùng được để trống giới hạn trên`)
    }
    if (isLast && bracket.upperBound != null) {
      throw new Error('Bậc cuối cùng phải để trống giới hạn trên')
    }
    if (!isLast && normalized[index + 1].lowerBound !== bracket.upperBound) {
      throw new Error(`Bậc ${index + 2} phải bắt đầu từ ${bracket.upperBound}`)
    }
  })

  return normalized
}

const TaxPolicyFormModal = ({ open, policy, onCancel, onSubmit }: TaxPolicyFormModalProps) => {
  const [form] = Form.useForm<TaxPolicyFormValues>()
  const { message } = App.useApp()
  const isEditing = Boolean(policy)

  useEffect(() => {
    if (!open) return
    form.resetFields()
    form.setFieldsValue(toFormValues(policy))
  }, [open, policy, form])

  const handleFinish = async (values: TaxPolicyFormValues) => {
    try {
      const brackets = validateBrackets(values.brackets)
      const payload: CreateTaxPolicyRequest = {
        name: values.name.trim(),
        effectiveFrom: values.effectiveFrom.format('YYYY-MM-DD'),
        effectiveTo: values.effectiveTo ? values.effectiveTo.format('YYYY-MM-DD') : null,
        description: values.description?.trim() || undefined,
        brackets
      }
      const isSaved = await onSubmit(payload, policy?.id)
      if (isSaved) onCancel()
    } catch (error) {
      message.error(error instanceof Error ? error.message : 'Dữ liệu biểu thuế không hợp lệ')
    }
  }

  return (
    <Modal
      open={open}
      onCancel={onCancel}
      width={860}
      destroyOnHidden
      maskClosable={false}
      title={
        <div>
          <div className='text-base font-semibold'>{isEditing ? 'Cập nhật biểu thuế TNCN' : 'Thêm biểu thuế TNCN'}</div>
          <div className='text-xs font-normal text-slate-500'>
            Mỗi dòng là một bậc lũy tiến: thu nhập tính thuế bắt đầu, kết thúc và thuế suất tương ứng.
          </div>
        </div>
      }
      footer={
        <Flex justify='flex-end' gap={8}>
          <Button onClick={onCancel}>Hủy</Button>
          <Button type='primary' onClick={() => form.submit()}>
            {isEditing ? 'Lưu thay đổi' : 'Tạo biểu thuế'}
          </Button>
        </Flex>
      }
    >
      <Form form={form} layout='vertical' onFinish={handleFinish} initialValues={toFormValues(policy)} className='mt-4'>
        <Row gutter={12}>
          <Col xs={24} md={14}>
            <Form.Item name='name' label='Tên biểu thuế' rules={[{ required: true, message: 'Nhập tên biểu thuế' }]}>
              <Input maxLength={100} placeholder='Ví dụ: Biểu thuế TNCN từ 01/07/2026' />
            </Form.Item>
          </Col>
          <Col xs={12} md={5}>
            <Form.Item
              name='effectiveFrom'
              label='Hiệu lực từ'
              rules={[{ required: true, message: 'Chọn ngày bắt đầu' }]}
            >
              <DatePicker format='DD/MM/YYYY' className='!w-full' />
            </Form.Item>
          </Col>
          <Col xs={12} md={5}>
            <Form.Item
              name='effectiveTo'
              label='Hiệu lực đến'
              dependencies={['effectiveFrom']}
              rules={[
                ({ getFieldValue }) => ({
                  validator(_, value) {
                    const from = getFieldValue('effectiveFrom') as Dayjs | null
                    if (value && from && value.isBefore(from, 'day')) {
                      return Promise.reject(new Error('Phải sau ngày bắt đầu'))
                    }
                    return Promise.resolve()
                  }
                })
              ]}
            >
              <DatePicker format='DD/MM/YYYY' className='!w-full' placeholder='Không giới hạn' />
            </Form.Item>
          </Col>
        </Row>

        <Form.Item name='description' label='Mô tả / căn cứ pháp lý'>
          <Input.TextArea
            maxLength={500}
            autoSize={{ minRows: 2, maxRows: 4 }}
            placeholder='Ví dụ: Biểu thuế 5 bậc theo Luật 109/2025/QH15'
          />
        </Form.Item>

        <Flex vertical gap={8}>
          <div>
            <Typography.Text strong>Các bậc thuế</Typography.Text>
            <div className='mt-1 text-xs text-slate-500'>
              Bậc đầu tiên bắt đầu từ 0. Bậc cuối cùng để trống “Đến” để thể hiện không giới hạn.
            </div>
          </div>

          <Form.List name='brackets'>
            {(fields, { add, remove }) => (
              <Flex vertical gap={8}>
                {fields.map(({ key, name, ...restField }, index) => (
                  <div key={key} className='rounded-xl border border-slate-200 bg-slate-50/60 p-3'>
                    <Flex align='center' justify='space-between' gap={8} className='mb-2'>
                      <span className='text-sm font-medium text-slate-700'>Bậc {index + 1}</span>
                      <Button
                        type='text'
                        danger
                        size='small'
                        icon={<DeleteOutlined />}
                        disabled={fields.length === 1}
                        onClick={() => remove(name)}
                      >
                        Xóa
                      </Button>
                    </Flex>

                    <Row gutter={8}>
                      <Col xs={24} sm={8}>
                        <Form.Item
                          {...restField}
                          name={[name, 'lowerBound']}
                          label='Thu nhập tính thuế từ'
                          rules={[{ required: true, message: 'Nhập mức bắt đầu' }]}
                          className='!mb-1'
                        >
                          <InputNumber
                            min={0}
                            step={1000000}
                            className='!w-full'
                            addonAfter='đ'
                            formatter={formatThousands}
                            parser={parseThousands}
                          />
                        </Form.Item>
                      </Col>
                      <Col xs={24} sm={8}>
                        <Form.Item
                          {...restField}
                          name={[name, 'upperBound']}
                          label='Thu nhập tính thuế đến'
                          className='!mb-1'
                        >
                          <InputNumber
                            min={0}
                            step={1000000}
                            className='!w-full'
                            addonAfter='đ'
                            placeholder='Không giới hạn'
                            formatter={formatOptionalThousands}
                            parser={parseThousands}
                          />
                        </Form.Item>
                      </Col>
                      <Col xs={24} sm={8}>
                        <Form.Item
                          {...restField}
                          name={[name, 'rate']}
                          label='Thuế suất'
                          rules={[{ required: true, message: 'Nhập thuế suất' }]}
                          className='!mb-1'
                        >
                          <InputNumber min={0} max={100} step={0.5} precision={2} className='!w-full' addonAfter='%' />
                        </Form.Item>
                      </Col>
                    </Row>

                    <div className='mt-1 text-xs text-slate-400'>
                      {index === 0 ? 'Bắt đầu từ 0đ.' : `Nên bắt đầu đúng bằng mức kết thúc của bậc ${index}.`}
                    </div>
                  </div>
                ))}

                <Button
                  type='dashed'
                  icon={<PlusOutlined />}
                  onClick={() => {
                    const brackets = form.getFieldValue('brackets') as TaxBracketFormValue[]
                    const last = brackets?.[brackets.length - 1]
                    add({
                      lowerBound: last?.upperBound ?? 0,
                      upperBound: null,
                      rate: 5
                    })
                  }}
                >
                  Thêm bậc thuế
                </Button>
              </Flex>
            )}
          </Form.List>
        </Flex>

        <div className='mt-4 flex items-start gap-2 rounded-xl bg-blue-50/70 px-3 py-2.5 text-xs text-blue-700'>
          <InfoCircleOutlined className='mt-0.5 shrink-0' />
          <span>
            Các khoảng hiệu lực không được chồng lấn. Khi tính lương, hệ thống chọn biểu thuế có hiệu lực tại ngày cuối
            kỳ lương; kỳ cũ vẫn giữ biểu thuế lịch sử.
          </span>
        </div>
      </Form>
    </Modal>
  )
}

export default TaxPolicyFormModal
