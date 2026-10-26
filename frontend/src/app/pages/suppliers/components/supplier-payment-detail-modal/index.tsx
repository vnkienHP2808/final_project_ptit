import { Alert, Button, Descriptions, Flex, Modal, Tag, Typography } from 'antd'
import { DollarOutlined } from '@ant-design/icons'
import type { SupplierPayment, SupplierRef } from '@/shared/types/supplier.type'
import { formatCurrency } from '@/shared/utils/number.util'
import { formatSupplierDate, SUPPLIER_PAYMENT_KIND_META, SUPPLIER_PAYMENT_METHOD_META } from '../../supplier.util'

interface SupplierPaymentDetailModalProps {
  open: boolean
  supplier: SupplierRef | null
  payment: SupplierPayment | null
  onCancel: () => void
}

const SupplierPaymentDetailModal = ({ open, supplier, payment, onCancel }: SupplierPaymentDetailModalProps) => (
  <Modal
    open={open}
    onCancel={onCancel}
    width={720}
    footer={
      <Flex justify='flex-end'>
        <Button onClick={onCancel}>Đóng</Button>
      </Flex>
    }
    title={
      <Flex align='center' gap={10}>
        <Flex align='center' justify='center' className='size-9 rounded-xl bg-rose-50 text-rose-500'>
          <DollarOutlined />
        </Flex>
        <div>
          <div className='text-base font-semibold'>Chi tiết phiếu chi</div>
          <div className='text-xs font-normal text-slate-500'>
            {payment?.code ?? 'Thông tin phiếu chi nhà cung cấp'}
          </div>
        </div>
      </Flex>
    }
  >
    <div className='mt-4 flex flex-col gap-4'>
      {payment ? (
        <Descriptions bordered size='small' column={2}>
          <Descriptions.Item label='Mã phiếu chi'>
            <Typography.Text strong>{payment.code}</Typography.Text>
          </Descriptions.Item>
          <Descriptions.Item label='Ngày trả'>{formatSupplierDate(payment.paymentDate)}</Descriptions.Item>
          <Descriptions.Item label='Nhà cung cấp'>{supplier?.name ?? '—'}</Descriptions.Item>
          <Descriptions.Item label='Mã NCC'>{supplier?.code ?? '—'}</Descriptions.Item>
          <Descriptions.Item label='Số tiền'>
            <span className='font-semibold text-rose-600'>{formatCurrency(Number(payment.amount))}</span>
          </Descriptions.Item>
          <Descriptions.Item label='Hình thức'>{SUPPLIER_PAYMENT_METHOD_META[payment.paymentMethod]}</Descriptions.Item>
          <Descriptions.Item label='Loại'>
            <Tag color={SUPPLIER_PAYMENT_KIND_META[payment.kind].color}>
              {SUPPLIER_PAYMENT_KIND_META[payment.kind].label}
            </Tag>
          </Descriptions.Item>
          <Descriptions.Item label='Ghi chú'>
            {payment.note || <span className='text-slate-400'>—</span>}
          </Descriptions.Item>
        </Descriptions>
      ) : (
        <Alert type='info' showIcon message='Không có dữ liệu phiếu chi' />
      )}

      <Alert
        type='info'
        showIcon
        message='Chi tiết phân bổ phiếu chi đang chờ API'
        description='Thông tin phân bổ tiền trả vào từng phiếu nhập sẽ được hiển thị khi API chi tiết phiếu chi được cập nhật.'
      />
    </div>
  </Modal>
)

export default SupplierPaymentDetailModal
