import { useEffect, useState } from 'react'
import { Alert, Button, Descriptions, Empty, Flex, Modal, Spin, Table, Tag, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { FileTextOutlined } from '@ant-design/icons'
import invoiceService from '@/shared/services/invoice.service'
import type { InvoiceDetail, InvoiceItemDetail } from '@/shared/types/invoice.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatCurrency, formatNumber } from '@/shared/utils/number.util'
import {
  formatCustomerDate,
  formatDiscountRate,
  INVOICE_PAYMENT_META,
  INVOICE_STATUS_META,
  INVOICE_TYPE_META
} from '../../customer.util'

interface CustomerInvoiceDetailModalProps {
  open: boolean
  invoiceId: number | null
  onCancel: () => void
}

const CustomerInvoiceDetailModal = ({ open, invoiceId, onCancel }: CustomerInvoiceDetailModalProps) => {
  const [detail, setDetail] = useState<InvoiceDetail | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    if (!open || !invoiceId) {
      setDetail(null)
      setLoadError(null)
      return
    }
    let isCancelled = false

    const fetchDetail = async () => {
      setIsLoading(true)
      setLoadError(null)
      try {
        const response = await invoiceService.getDetail(invoiceId)
        if (!isCancelled) setDetail(response.data.data)
      } catch (error) {
        if (!isCancelled) setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchDetail()
    return () => {
      isCancelled = true
    }
  }, [open, invoiceId, reloadKey])

  const columns: ColumnsType<InvoiceItemDetail> = [
    {
      title: 'SKU',
      dataIndex: 'sku',
      key: 'sku',
      width: 150,
      render: (sku: string) => (
        <Typography.Text strong className='text-slate-800'>
          {sku}
        </Typography.Text>
      )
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
      width: 90,
      align: 'right',
      render: (quantity: number) => formatNumber(Number(quantity))
    },
    {
      title: 'Đơn giá',
      dataIndex: 'unitPrice',
      key: 'unitPrice',
      width: 130,
      align: 'right',
      render: (unitPrice: number) => formatCurrency(Number(unitPrice))
    },
    {
      title: 'Chiết khấu',
      dataIndex: 'discountRate',
      key: 'discountRate',
      width: 100,
      align: 'right',
      render: (discountRate: number) => formatDiscountRate(Number(discountRate))
    },
    {
      title: 'Tiền CK',
      dataIndex: 'discountAmount',
      key: 'discountAmount',
      width: 120,
      align: 'right',
      render: (discountAmount: number) => formatCurrency(Number(discountAmount))
    },
    {
      title: 'VAT',
      dataIndex: 'taxRate',
      key: 'taxRate',
      width: 80,
      align: 'right',
      render: (taxRate: number) => formatDiscountRate(Number(taxRate))
    },
    {
      title: 'Tiền thuế',
      dataIndex: 'taxAmount',
      key: 'taxAmount',
      width: 120,
      align: 'right',
      render: (taxAmount: number) => formatCurrency(Number(taxAmount))
    },
    {
      title: 'Thành tiền',
      dataIndex: 'lineTotal',
      key: 'lineTotal',
      width: 140,
      align: 'right',
      render: (lineTotal: number) => (
        <span className='font-medium text-slate-800'>{formatCurrency(Number(lineTotal))}</span>
      )
    }
  ]

  const totalQuantity = detail?.items.reduce((sum, item) => sum + Number(item.quantity), 0) ?? 0

  return (
    <Modal
      open={open}
      onCancel={onCancel}
      width={1080}
      footer={
        <Flex justify='flex-end'>
          <Button onClick={onCancel}>Đóng</Button>
        </Flex>
      }
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-sky-50 text-sky-600'>
            <FileTextOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>Chi tiết hóa đơn</div>
            <div className='text-xs font-normal text-slate-500'>{detail?.code ?? 'Thông tin hóa đơn bán hàng'}</div>
          </div>
        </Flex>
      }
    >
      <div className='mt-4 flex flex-col gap-4'>
        {isLoading && !detail ? (
          <Flex justify='center' className='py-12'>
            <Spin />
          </Flex>
        ) : loadError ? (
          <Alert
            type='error'
            showIcon
            message='Không tải được chi tiết hóa đơn'
            description={loadError}
            action={
              <Button size='small' onClick={() => setReloadKey((key) => key + 1)}>
                Thử lại
              </Button>
            }
          />
        ) : detail ? (
          <>
            <Descriptions bordered size='small' column={2}>
              <Descriptions.Item label='Mã hóa đơn'>
                <Typography.Text strong>{detail.code}</Typography.Text>
              </Descriptions.Item>
              <Descriptions.Item label='Loại'>
                <Tag color={INVOICE_TYPE_META[detail.type].color}>{INVOICE_TYPE_META[detail.type].label}</Tag>
              </Descriptions.Item>
              <Descriptions.Item label='Khách hàng'>{detail.customerName || 'Khách lẻ'}</Descriptions.Item>
              <Descriptions.Item label='Điện thoại'>
                {detail.customerPhone || <span className='text-slate-400'>—</span>}
              </Descriptions.Item>
              <Descriptions.Item label='Kho bán'>{detail.warehouseName}</Descriptions.Item>
              <Descriptions.Item label='Thanh toán'>
                {detail.paymentMethod ? (
                  INVOICE_PAYMENT_META[detail.paymentMethod]
                ) : (
                  <span className='text-slate-400'>—</span>
                )}
              </Descriptions.Item>
              <Descriptions.Item label='Trạng thái'>
                <Tag color={INVOICE_STATUS_META[detail.status].color}>{INVOICE_STATUS_META[detail.status].label}</Tag>
              </Descriptions.Item>
              <Descriptions.Item label='Thời gian'>{formatCustomerDate(detail.createdAt)}</Descriptions.Item>
              <Descriptions.Item label='Người tạo'>{detail.createdByName || '—'}</Descriptions.Item>
              <Descriptions.Item label='Số món'>{detail.items.length}</Descriptions.Item>
            </Descriptions>

            {detail.stockWarnings.length > 0 && (
              <Alert
                type='warning'
                showIcon
                message='Cảnh báo tồn kho'
                description={detail.stockWarnings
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
              columns={columns}
              dataSource={detail.items}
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
                  {detail.items.length} dòng hàng · {formatNumber(totalQuantity)} sản phẩm
                </span>
                <span className='text-xs text-slate-500'>
                  Số tiền đã bao gồm chiết khấu và thuế GTGT tại thời điểm bán.
                </span>
              </div>

              <div className='w-full max-w-xs shrink-0'>
                <Flex justify='space-between' className='text-sm text-slate-600'>
                  <span>Tiền hàng</span>
                  <span>{formatCurrency(Number(detail.subtotal))}</span>
                </Flex>
                <Flex justify='space-between' className='mt-1 text-sm text-slate-600'>
                  <span>Chiết khấu</span>
                  <span>-{formatCurrency(Number(detail.discountAmount))}</span>
                </Flex>
                <Flex justify='space-between' className='mt-1 text-sm text-slate-600'>
                  <span>Thuế GTGT</span>
                  <span>{formatCurrency(Number(detail.taxAmount))}</span>
                </Flex>
                <Flex justify='space-between' className='mt-2 border-t border-slate-200 pt-2'>
                  <Typography.Text strong>Tổng cộng</Typography.Text>
                  <Typography.Text strong className='text-sky-600'>
                    {formatCurrency(Number(detail.totalAmount))}
                  </Typography.Text>
                </Flex>
              </div>
            </Flex>
          </>
        ) : null}
      </div>
    </Modal>
  )
}

export default CustomerInvoiceDetailModal
