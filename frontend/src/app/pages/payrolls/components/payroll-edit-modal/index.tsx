import { Alert, Descriptions, Form, InputNumber, Modal, Typography } from 'antd'
import { useEffect } from 'react'
import type { PayrollRow, PayrollUpdateRequest } from '@/shared/types/payroll.type'
import { formatCurrency } from '@/shared/utils/number.util'

interface PayrollEditFormValues {
  allowance: number
  bonus: number
  otherDeduction: number
}

interface PayrollEditModalProps {
  row: PayrollRow | null
  isSaving: boolean
  onCancel: () => void
  onSubmit: (payload: PayrollUpdateRequest) => Promise<boolean>
}

const PayrollEditModal = ({ row, isSaving, onCancel, onSubmit }: PayrollEditModalProps) => {
  const [form] = Form.useForm<PayrollEditFormValues>()

  useEffect(() => {
    if (!row) {
      form.resetFields()
      return
    }

    form.setFieldsValue({
      allowance: Number(row.allowance),
      bonus: Number(row.bonus),
      otherDeduction: Number(row.otherDeduction)
    })
  }, [row, form])

  const handleSubmit = async () => {
    const values = await form.validateFields().catch(() => null)
    if (!values) return

    const saved = await onSubmit({
      allowance: Number(values.allowance ?? 0),
      bonus: Number(values.bonus ?? 0),
      otherDeduction: Number(values.otherDeduction ?? 0)
    })
    if (saved) form.resetFields()
  }

  return (
    <Modal
      title={`Sửa lương · ${row?.fullName ?? ''}`}
      open={Boolean(row)}
      onOk={handleSubmit}
      confirmLoading={isSaving}
      onCancel={onCancel}
      okText='Lưu thay đổi'
      cancelText='Hủy'
      width={640}
      destroyOnClose
    >
      {row && (
        <div className='mt-3 space-y-4'>
          <div className='rounded-xl border border-slate-200 bg-slate-50 px-4 py-3'>
            <Typography.Text strong className='block text-slate-800'>
              {row.fullName}
            </Typography.Text>
            <div className='mt-0.5 text-xs text-slate-500'>
              {row.employeeCode} · {row.standardDays} ngày công chuẩn · {Number(row.workDays)} công thực tế
            </div>
          </div>

          <Descriptions
            size='small'
            column={2}
            items={[
              { key: 'totalIncome', label: 'Tổng thu nhập', children: formatCurrency(Number(row.totalIncome)) },
              { key: 'netSalary', label: 'Thực nhận hiện tại', children: formatCurrency(Number(row.netSalary)) },
              {
                key: 'insuranceDeduction',
                label: 'Bảo hiểm',
                children: formatCurrency(Number(row.insuranceDeduction))
              },
              { key: 'pitAmount', label: 'Thuế TNCN', children: formatCurrency(Number(row.pitAmount)) }
            ]}
          />

          <Form form={form} layout='vertical'>
            <div className='grid gap-4 sm:grid-cols-3'>
              <Form.Item name='allowance' label='Phụ cấp' rules={[{ required: true, message: 'Nhập phụ cấp' }]}>
                <InputNumber min={0} step={100000} className='!w-full' addonAfter='đ' />
              </Form.Item>
              <Form.Item name='bonus' label='Thưởng' rules={[{ required: true, message: 'Nhập thưởng' }]}>
                <InputNumber min={0} step={100000} className='!w-full' addonAfter='đ' />
              </Form.Item>
              <Form.Item
                name='otherDeduction'
                label='Khấu trừ khác'
                rules={[{ required: true, message: 'Nhập khấu trừ khác' }]}
              >
                <InputNumber min={0} step={100000} className='!w-full' addonAfter='đ' />
              </Form.Item>
            </div>
          </Form>

          <Alert
            type='info'
            showIcon
            message='Thực nhận được tính lại ngay sau khi lưu'
            description='Khấu trừ khác không được vượt quá giới hạn theo quy tắc lương đang hiệu lực (tối đa 30% phần lương còn lại sau bảo hiểm và thuế).'
          />
        </div>
      )}
    </Modal>
  )
}

export default PayrollEditModal
