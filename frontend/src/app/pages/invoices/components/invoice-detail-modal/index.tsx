import { Alert, Button, Descriptions, Empty, Flex, Modal, Table, Tag, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { CheckCircleOutlined, CloseCircleOutlined, FileTextOutlined } from '@ant-design/icons'
import type { InvoiceDetail, InvoiceItemDetail } from '@/shared/types/invoice.type'
import { formatCurrency, formatNumber } from '@/shared/utils/number.util'
import {
  formatInvoiceDateTime,
  INVOICE_PAYMENT_META,
  INVOICE_STATUS_META,
  INVOICE_TYPE_LABELS
} from '../../invoice.util'

interface InvoiceDetailModalProps {
  invoice: InvoiceDetail | null
  loadingInvoiceId: number | null
  onClose: () => void
  onConfirm: (id: number) => void
  onCancel: (id: number) => void
}

const itemColumns: ColumnsType<InvoiceItemDetail> = [
  {
    title: 'SKU',
    dataIndex: 'sku',
    key: 'sku',
    width: 140,
    render: (value: string) => <Typography.Text strong>{value}</Typography.Text>
  },
  {
    title: 'Sản phẩm',
    dataIndex: 'variantName',
    key: 'variantName',
    width: 200
  },
  {
    title: 'SL',
    dataIndex: 'quantity',
    key: 'quantity',
    width: 80,
    align: 'right',
    render: (value: number) => formatNumber(Number(value))
  },
  {
    title: 'Đơn giá',
    dataIndex: 'unitPrice',
    key: 'unitPrice',
    width: 120,
    align: 'right',
    render: (value: number) => formatCurrency(Number(value))
  },
  {
    title: 'Chiết khấu',
    dataIndex: 'discountRate',
    key: 'discountRate',
    width: 110,
    align: 'right',
    render: (value: number) => `${Number(value).toLocaleString('vi-VN')}%`
  },
  {
    title: 'Tiền CK',
    dataIndex: 'discountAmount',
    key: 'discountAmount',
    width: 120,
    align: 'right',
    render: (value: number) => formatCurrency(Number(value))
  },
  {
    title: 'VAT',
    dataIndex: 'taxRate',
    key: 'taxRate',
    width: 80,
    align: 'right',
    render: (value: number) => `${Number(value).toLocaleString('vi-VN')}%`
  },
  {
    title: 'Tiền thuế',
    dataIndex: 'taxAmount',
    key: 'taxAmount',
    width: 120,
    align: 'right',
    render: (value: number) => formatCurrency(Number(value))
  },
  {
    title: 'Thành tiền',
    dataIndex: 'lineTotal',
    key: 'lineTotal',
    width: 140,
    align: 'right',
    render: (value: number) => <span className='font-semibold text-slate-800'>{formatCurrency(Number(value))}</span>
  }
]

const InvoiceDetailModal = ({ invoice, loadingInvoiceId, onClose, onConfirm, onCancel }: InvoiceDetailModalProps) => {
  const canResolveTransfer = invoice?.status === 'DRAFT' && invoice.paymentMethod === 'TRANSFER'
  const totalQuantity = invoice?.items.reduce((sum, item) => sum + Number(item.quantity), 0) ?? 0

  return (
    <Modal
      open={Boolean(invoice)}
      onCancel={onClose}
      width={1080}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-sky-50 text-sky-600'>
            <FileTextOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>Chi tiết hóa đơn</div>
            <div className='text-xs font-normal text-slate-500'>{invoice?.code ?? 'Thông tin hóa đơn bán hàng'}</div>
          </div>
        </Flex>
      }
      footer={
        <Flex justify='space-between' gap={8} wrap>
          <Button onClick={onClose}>Đóng</Button>
          {invoice && canResolveTransfer && (
            <Flex gap={8}>
              <Button
                danger
                icon={<CloseCircleOutlined />}
                loading={loadingInvoiceId === invoice.id}
                onClick={() => onCancel(invoice.id)}
              >
                Hủy hóa đơn
              </Button>
              <Button
                type='primary'
                icon={<CheckCircleOutlined />}
                loading={loadingInvoiceId === invoice.id}
                onClick={() => onConfirm(invoice.id)}
              >
                Xác nhận đã nhận tiền
              </Button>
            </Flex>
          )}
        </Flex>
      }
    >
      {invoice && (
        <div className='mt-4 flex flex-col gap-4'>
          <Descriptions bordered size='small' column={{ xs: 1, sm: 2 }}>
            <Descriptions.Item label='Mã hóa đơn'>
              <Typography.Text strong>{invoice.code}</Typography.Text>
            </Descriptions.Item>
            <Descriptions.Item label='Loại'>
              <Tag color={invoice.type === 'RETURN' ? 'volcano' : 'blue'}>{INVOICE_TYPE_LABELS[invoice.type]}</Tag>
            </Descriptions.Item>
            <Descriptions.Item label='Khách hàng'>{invoice.customerName || 'Khách lẻ'}</Descriptions.Item>
            <Descriptions.Item label='Điện thoại'>{invoice.customerPhone || '—'}</Descriptions.Item>
            <Descriptions.Item label='Kho bán'>{invoice.warehouseName}</Descriptions.Item>
            <Descriptions.Item label='Thanh toán'>
              <Tag color={INVOICE_PAYMENT_META[invoice.paymentMethod].color}>
                {INVOICE_PAYMENT_META[invoice.paymentMethod].label}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label='Trạng thái'>
              <Tag color={INVOICE_STATUS_META[invoice.status].color}>{INVOICE_STATUS_META[invoice.status].label}</Tag>
            </Descriptions.Item>
            <Descriptions.Item label='Thời gian'>{formatInvoiceDateTime(invoice.createdAt)}</Descriptions.Item>
            <Descriptions.Item label='Người tạo'>{invoice.createdByName || '—'}</Descriptions.Item>
            <Descriptions.Item label='Số dòng hàng'>{invoice.items.length}</Descriptions.Item>
          </Descriptions>

          {invoice.stockWarnings.length > 0 && (
            <Alert
              type='warning'
              showIcon
              message='Cảnh báo tồn kho sau khi bán'
              description={invoice.stockWarnings
                .map(
                  (warning) =>
                    `${warning.sku} · ${warning.variantName}: cần ${formatNumber(
                      Number(warning.requestedQuantity)
                    )}, còn ${formatNumber(Number(warning.availableStock))}`
                )
                .join('; ')}
            />
          )}

          <Table<InvoiceItemDetail>
            rowKey='variantId'
            columns={itemColumns}
            dataSource={invoice.items}
            pagination={false}
            size='small'
            scroll={{ x: 1000 }}
            locale={{
              emptyText: <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description='Hóa đơn chưa có dòng hàng nào' />
            }}
          />

          <Flex
            justify='space-between'
            align='center'
            gap={24}
            wrap
            className='rounded-xl border border-slate-200 bg-slate-50/80 p-4'
          >
            <div className='flex min-w-[220px] flex-1 flex-col gap-1'>
              <Typography.Text strong>Tổng kết hóa đơn</Typography.Text>
              <span className='text-sm text-slate-600'>
                {invoice.items.length} dòng hàng · {formatNumber(totalQuantity)} sản phẩm
              </span>
              <span className='text-xs text-slate-500'>
                Số tiền đã bao gồm chiết khấu và thuế GTGT tại thời điểm bán.
              </span>
            </div>

            <div className='w-full max-w-xs shrink-0'>
              <Flex justify='space-between' className='text-sm text-slate-600'>
                <span>Tiền hàng</span>
                <span>{formatCurrency(Number(invoice.subtotal))}</span>
              </Flex>
              <Flex justify='space-between' className='mt-1 text-sm text-slate-600'>
                <span>Chiết khấu</span>
                <span>-{formatCurrency(Number(invoice.discountAmount))}</span>
              </Flex>
              <Flex justify='space-between' className='mt-1 text-sm text-slate-600'>
                <span>Thuế GTGT</span>
                <span>{formatCurrency(Number(invoice.taxAmount))}</span>
              </Flex>
              <Flex justify='space-between' className='mt-2 border-t border-slate-200 pt-2'>
                <Typography.Text strong>Tổng cộng</Typography.Text>
                <Typography.Text strong className='text-sky-600'>
                  {formatCurrency(Number(invoice.totalAmount))}
                </Typography.Text>
              </Flex>
            </div>
          </Flex>
        </div>
      )}
    </Modal>
  )
}

export default InvoiceDetailModal
