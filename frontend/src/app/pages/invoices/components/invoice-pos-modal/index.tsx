import { useEffect, useRef, useState } from 'react'
import { Alert, Button, Card, Flex, Input, InputNumber, Modal, Radio, Select, Table, Tag, Typography } from 'antd'
import type { InputRef } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { BarcodeOutlined, DeleteOutlined, SearchOutlined, ShoppingCartOutlined, UserOutlined } from '@ant-design/icons'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import useWarehouseOptions from '@/shared/hook/useWarehouseOptions'
import customerService from '@/shared/services/customer.service'
import invoiceService from '@/shared/services/invoice.service'
import productService from '@/shared/services/product.service'
import type { CustomerPos } from '@/shared/types/customer.type'
import type {
  CreateInvoiceRequest,
  InitTransferResponse,
  InvoiceDetail,
  InvoicePaymentMethod
} from '@/shared/types/invoice.type'
import type { VariantPos } from '@/shared/types/product.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatCurrency, formatNumber } from '@/shared/utils/number.util'

interface InvoicePosModalProps {
  open: boolean
  onCancel: () => void
  onCashCreated: (invoice: InvoiceDetail) => void
  onTransferCreated: (info: InitTransferResponse) => void
}

interface CartLine {
  variant: VariantPos
  quantity: number
  // null = dùng chiết khấu mặc định theo nhóm khách hàng
  discountRate: number | null
}

const CUSTOMER_GROUP_LABELS: Record<CustomerPos['customerGroup'], string> = {
  RETAIL: 'Khách lẻ',
  WHOLESALE: 'Khách buôn',
  VIP: 'Khách VIP'
}

const calculateLine = (line: CartLine, defaultDiscountRate: number | null) => {
  const quantity = Number(line.quantity)
  const unitPrice = Number(line.variant.salePrice)
  const lineSubtotal = unitPrice * quantity
  const discountRate = line.discountRate ?? defaultDiscountRate ?? 0
  const lineDiscount = Math.round((lineSubtotal * discountRate) / 100)
  const taxableAmount = lineSubtotal - lineDiscount
  const taxRate = Number(line.variant.taxRate ?? 0)
  const lineTax = Math.round((taxableAmount * taxRate) / 100)

  return {
    discountRate,
    lineSubtotal,
    lineDiscount,
    lineTax,
    lineTotal: taxableAmount + lineTax
  }
}

const InvoicePosModal = ({ open, onCancel, onCashCreated, onTransferCreated }: InvoicePosModalProps) => {
  const { showError, showSuccess } = useNotificationHook()
  const {
    warehouses,
    defaultWarehouse,
    isLoading: isWarehouseLoading,
    loadError: warehouseError
  } = useWarehouseOptions()

  const [warehouseId, setWarehouseId] = useState<number | undefined>(undefined)
  const [barcode, setBarcode] = useState('')
  const [isScanning, setIsScanning] = useState(false)
  const [cart, setCart] = useState<CartLine[]>([])
  const [customerPhone, setCustomerPhone] = useState('')
  const [customer, setCustomer] = useState<CustomerPos | null>(null)
  const [isCustomerLoading, setIsCustomerLoading] = useState(false)
  const [customerError, setCustomerError] = useState<string | null>(null)
  const [paymentMethod, setPaymentMethod] = useState<InvoicePaymentMethod>('CASH')
  const [isSubmitting, setIsSubmitting] = useState(false)

  const barcodeInputRef = useRef<InputRef>(null)

  useEffect(() => {
    if (!open) return
    setBarcode('')
    setCart([])
    setCustomerPhone('')
    setCustomer(null)
    setCustomerError(null)
    setPaymentMethod('CASH')
    setWarehouseId(undefined)

    const timer = window.setTimeout(() => barcodeInputRef.current?.focus(), 150)
    return () => window.clearTimeout(timer)
  }, [open])

  // Kho mặc định chỉ được nạp sau khi danh sách kho tải xong; không ghi đè kho người dùng đã chọn
  useEffect(() => {
    if (open && defaultWarehouse) setWarehouseId((current) => current ?? defaultWarehouse.id)
  }, [open, defaultWarehouse])

  const handleScan = async () => {
    const keyword = barcode.trim()
    if (!keyword) return

    setIsScanning(true)
    try {
      const response = await productService.getVariantPos(keyword)
      const variant = response.data.data
      setCart((current) => {
        const existing = current.find((line) => line.variant.id === variant.id)
        if (existing) {
          return current.map((line) =>
            line.variant.id === variant.id ? { ...line, quantity: line.quantity + 1 } : line
          )
        }
        return [...current, { variant, quantity: 1, discountRate: null }]
      })
      setBarcode('')
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setIsScanning(false)
      barcodeInputRef.current?.focus()
    }
  }

  const handleLookupCustomer = async () => {
    const phone = customerPhone.trim()
    if (!phone) {
      setCustomerError('Vui lòng nhập số điện thoại khách hàng')
      return
    }

    setIsCustomerLoading(true)
    setCustomerError(null)
    try {
      const response = await customerService.getPos(phone)
      setCustomer(response.data.data)
      setCustomerPhone(response.data.data.phone ?? phone)
    } catch (error) {
      setCustomer(null)
      setCustomerError(getErrorMessage(error))
    } finally {
      setIsCustomerLoading(false)
    }
  }

  const clearCustomer = () => {
    setCustomer(null)
    setCustomerPhone('')
    setCustomerError(null)
  }

  const updateQuantity = (variantId: number, value: number | null) => {
    setCart((current) =>
      current.map((line) =>
        line.variant.id === variantId ? { ...line, quantity: value && value > 0 ? value : 1 } : line
      )
    )
  }

  const updateDiscountRate = (variantId: number, value: number | null) => {
    setCart((current) =>
      current.map((line) =>
        line.variant.id === variantId ? { ...line, discountRate: value === null ? null : Number(value) } : line
      )
    )
  }

  const removeLine = (variantId: number) => {
    setCart((current) => current.filter((line) => line.variant.id !== variantId))
  }

  const defaultDiscountRate = customer?.defaultDiscountRate ?? null

  const totals = cart.reduce(
    (accumulator, line) => {
      const calculated = calculateLine(line, defaultDiscountRate)
      return {
        subtotal: accumulator.subtotal + calculated.lineSubtotal,
        discount: accumulator.discount + calculated.lineDiscount,
        tax: accumulator.tax + calculated.lineTax,
        total: accumulator.total + calculated.lineTotal
      }
    },
    { subtotal: 0, discount: 0, tax: 0, total: 0 }
  )

  const totalQuantity = cart.reduce((sum, line) => sum + Number(line.quantity), 0)
  const earnedPoints = Math.floor(totals.total / 10000)

  // Cảnh báo sớm nếu chiết khấu mặc định của nhóm khách vượt trần của một sản phẩm trong giỏ
  const hasDiscountConflict =
    defaultDiscountRate !== null &&
    cart.some((line) => defaultDiscountRate > Math.min(50, line.variant.maxDiscountRate ?? 50))

  const columns: ColumnsType<CartLine> = [
    {
      title: 'Sản phẩm',
      key: 'variant',
      render: (_, line) => (
        <div className='min-w-0'>
          <div className='font-medium text-slate-800'>{line.variant.variantName}</div>
          <div className='text-xs text-slate-500'>
            {line.variant.sku} · {line.variant.unit}
          </div>
          <div className='text-xs text-slate-400'>
            Trần chiết khấu {Math.min(50, line.variant.maxDiscountRate ?? 50)}%
            {Number(line.variant.taxRate ?? 0) > 0 && ` · VAT ${Number(line.variant.taxRate)}%`}
          </div>
        </div>
      )
    },
    {
      title: 'Đơn giá',
      key: 'salePrice',
      width: 110,
      align: 'right',
      render: (_, line) => formatCurrency(Number(line.variant.salePrice))
    },
    {
      title: 'SL',
      key: 'quantity',
      width: 90,
      render: (_, line) => (
        <InputNumber
          min={1}
          precision={0}
          value={line.quantity}
          onChange={(value) => updateQuantity(line.variant.id, value)}
          className='w-full'
          aria-label='Số lượng'
        />
      )
    },
    {
      title: 'CK (%)',
      key: 'discountRate',
      width: 100,
      render: (_, line) => (
        <InputNumber
          min={0}
          max={Math.min(50, line.variant.maxDiscountRate ?? 50)}
          precision={2}
          value={line.discountRate ?? undefined}
          placeholder={defaultDiscountRate !== null ? String(defaultDiscountRate) : '0'}
          onChange={(value) => updateDiscountRate(line.variant.id, value)}
          className='w-full'
          addonAfter='%'
          aria-label='Chiết khấu phần trăm'
        />
      )
    },
    {
      title: 'Thành tiền',
      key: 'lineTotal',
      width: 120,
      align: 'right',
      render: (_, line) => (
        <span className='font-semibold text-slate-800'>
          {formatCurrency(calculateLine(line, defaultDiscountRate).lineTotal)}
        </span>
      )
    },
    {
      title: '',
      key: 'remove',
      width: 48,
      align: 'right',
      render: (_, line) => (
        <Button
          type='text'
          danger
          icon={<DeleteOutlined />}
          onClick={() => removeLine(line.variant.id)}
          aria-label='Xóa dòng hàng'
        />
      )
    }
  ]

  const handleSubmit = async () => {
    if (!warehouseId) {
      showError('Vui lòng chọn kho bán hàng')
      return
    }
    if (cart.length === 0) {
      showError('Vui lòng thêm ít nhất một sản phẩm vào giỏ')
      return
    }

    const payload: CreateInvoiceRequest = {
      customerId: customer?.id ?? null,
      warehouseId,
      items: cart.map((line) => ({
        variantId: line.variant.id,
        quantity: Number(line.quantity),
        discountRate: line.discountRate
      }))
    }

    setIsSubmitting(true)
    try {
      if (paymentMethod === 'CASH') {
        const response = await invoiceService.createCash(payload)
        showSuccess(response.data.message)
        onCashCreated(response.data.data)
      } else {
        const response = await invoiceService.initTransfer(payload)
        showSuccess(response.data.message)
        onTransferCreated(response.data.data)
      }
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setIsSubmitting(false)
    }
  }

  const submitLabel = paymentMethod === 'CASH' ? 'Thu tiền mặt' : 'Tạo QR chuyển khoản'

  return (
    <Modal
      open={open}
      onCancel={onCancel}
      width={1120}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-sky-50 text-sky-600'>
            <ShoppingCartOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>Bán hàng tại quầy</div>
            <div className='text-xs font-normal text-slate-500'>Quét barcode, chọn khách hàng và thu tiền</div>
          </div>
        </Flex>
      }
      footer={
        <Flex justify='space-between' align='center' gap={12} wrap>
          <div>
            <div className='text-xs text-slate-500'>Tổng thanh toán</div>
            <div className='text-xl font-semibold text-sky-600'>{formatCurrency(totals.total)}</div>
          </div>
          <Flex gap={8}>
            <Button onClick={onCancel} disabled={isSubmitting}>
              Đóng
            </Button>
            <Button
              type='primary'
              icon={<ShoppingCartOutlined />}
              loading={isSubmitting}
              disabled={cart.length === 0}
              onClick={handleSubmit}
            >
              {submitLabel}
            </Button>
          </Flex>
        </Flex>
      }
    >
      <div className='mt-4 flex flex-col gap-4'>
        {warehouseError && (
          <Alert type='warning' showIcon message='Không tải được danh sách kho' description={warehouseError} />
        )}

        <div className='grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px]'>
          <div className='flex min-w-0 flex-col gap-4'>
            <Card size='small' className='!rounded-xl !border-slate-200' title='Quét sản phẩm'>
              <Input
                ref={barcodeInputRef}
                allowClear
                value={barcode}
                onChange={(event) => setBarcode(event.target.value)}
                onPressEnter={() => void handleScan()}
                prefix={<BarcodeOutlined className='text-slate-400' />}
                placeholder='Quét hoặc nhập barcode / SKU rồi nhấn Enter'
                disabled={isScanning}
                suffix={
                  <Button
                    type='text'
                    size='small'
                    icon={<SearchOutlined />}
                    loading={isScanning}
                    onClick={() => void handleScan()}
                    aria-label='Thêm sản phẩm vào giỏ'
                  />
                }
              />
            </Card>

            <Card
              size='small'
              className='!rounded-xl !border-slate-200'
              title={
                <Flex align='center' gap={8}>
                  <span>Giỏ hàng</span>
                  <Tag className='!mr-0' color='blue'>
                    {cart.length} dòng · {formatNumber(totalQuantity)} SP
                  </Tag>
                </Flex>
              }
            >
              <Table<CartLine>
                rowKey={(line) => line.variant.id}
                columns={columns}
                dataSource={cart}
                pagination={false}
                size='small'
                scroll={{ x: 720 }}
                locale={{ emptyText: 'Chưa có sản phẩm nào. Hãy quét barcode để thêm.' }}
              />
            </Card>
          </div>

          <div className='flex flex-col gap-4'>
            <Card size='small' className='!rounded-xl !border-slate-200' title='Khách hàng'>
              {customer ? (
                <div className='flex flex-col gap-2'>
                  <Flex align='center' justify='space-between' gap={8}>
                    <Flex align='center' gap={8} className='min-w-0'>
                      <UserOutlined className='text-sky-500' />
                      <Typography.Text strong className='truncate'>
                        {customer.name}
                      </Typography.Text>
                    </Flex>
                    <Button size='small' type='link' onClick={clearCustomer}>
                      Bỏ chọn
                    </Button>
                  </Flex>
                  <div className='text-sm text-slate-600'>{customer.phone || 'Chưa có SĐT'}</div>
                  <Flex gap={8} wrap>
                    <Tag color='blue'>{CUSTOMER_GROUP_LABELS[customer.customerGroup]}</Tag>
                    <Tag color='gold'>{formatNumber(customer.point)} điểm</Tag>
                    <Tag color='purple'>
                      CK mặc định {customer.defaultDiscountRate === null ? 0 : Number(customer.defaultDiscountRate)}%
                    </Tag>
                  </Flex>
                  {hasDiscountConflict && (
                    <Alert
                      type='warning'
                      showIcon
                      message='Chiết khấu nhóm vượt trần sản phẩm'
                      description='Một số sản phẩm có trần chiết khấu thấp hơn mức mặc định của nhóm. Hãy nhập chiết khấu thủ công cho các dòng đó.'
                    />
                  )}
                </div>
              ) : (
                <Flex vertical gap={8}>
                  <Input.Search
                    allowClear
                    value={customerPhone}
                    onChange={(event) => setCustomerPhone(event.target.value)}
                    onSearch={() => void handleLookupCustomer()}
                    placeholder='Số điện thoại khách hàng'
                    enterButton={
                      <Button type='primary' icon={<SearchOutlined />} loading={isCustomerLoading}>
                        Tìm
                      </Button>
                    }
                    loading={isCustomerLoading}
                  />
                  <Typography.Text className='text-xs text-slate-500'>
                    Bỏ trống nếu bán cho khách lẻ không tích điểm.
                  </Typography.Text>
                  {customerError && <Alert type='error' showIcon message={customerError} />}
                </Flex>
              )}
            </Card>

            <Card size='small' className='!rounded-xl !border-slate-200' title='Thông tin bán hàng'>
              <Flex vertical gap={12}>
                <div>
                  <Typography.Text className='mb-1.5 block text-xs font-medium text-slate-500'>Kho bán</Typography.Text>
                  <Select<number>
                    value={warehouseId}
                    onChange={setWarehouseId}
                    loading={isWarehouseLoading}
                    placeholder='Chọn kho bán'
                    className='w-full'
                    options={warehouses.map((warehouse) => ({
                      value: warehouse.id,
                      label: warehouse.isDefault ? `${warehouse.name} (mặc định)` : warehouse.name
                    }))}
                  />
                </div>

                <div>
                  <Typography.Text className='mb-1.5 block text-xs font-medium text-slate-500'>
                    Hình thức thanh toán
                  </Typography.Text>
                  <Radio.Group
                    value={paymentMethod}
                    onChange={(event) => setPaymentMethod(event.target.value as InvoicePaymentMethod)}
                    className='w-full'
                  >
                    <Flex vertical gap={8}>
                      <Radio value='CASH'>
                        <span className='font-medium text-slate-700'>Tiền mặt</span>
                        <span className='ml-1 text-xs text-slate-500'>· hoàn tất ngay, trừ kho</span>
                      </Radio>
                      <Radio value='TRANSFER'>
                        <span className='font-medium text-slate-700'>Chuyển khoản QR</span>
                        <span className='ml-1 text-xs text-slate-500'>· lưu nháp, chờ nhận tiền</span>
                      </Radio>
                    </Flex>
                  </Radio.Group>
                </div>
              </Flex>
            </Card>

            <Card size='small' className='!rounded-xl !border-slate-200' title='Tổng kết'>
              <Flex vertical gap={6}>
                <Flex justify='space-between' className='text-sm text-slate-600'>
                  <span>Tiền hàng</span>
                  <span>{formatCurrency(totals.subtotal)}</span>
                </Flex>
                <Flex justify='space-between' className='text-sm text-slate-600'>
                  <span>Chiết khấu</span>
                  <span>-{formatCurrency(totals.discount)}</span>
                </Flex>
                <Flex justify='space-between' className='text-sm text-slate-600'>
                  <span>Thuế GTGT</span>
                  <span>{formatCurrency(totals.tax)}</span>
                </Flex>
                <Flex justify='space-between' className='mt-2 border-t border-slate-200 pt-2'>
                  <Typography.Text strong>Khách phải trả</Typography.Text>
                  <Typography.Text strong className='text-sky-600'>
                    {formatCurrency(totals.total)}
                  </Typography.Text>
                </Flex>
                {customer && (
                  <Typography.Text className='text-xs text-emerald-600'>
                    Khách sẽ được cộng {formatNumber(earnedPoints)} điểm tích lũy.
                  </Typography.Text>
                )}
                {paymentMethod === 'TRANSFER' && (
                  <Typography.Text className='text-xs text-slate-500'>
                    Hóa đơn được lưu nháp và giữ chỗ 10 phút để khách quét QR chuyển khoản.
                  </Typography.Text>
                )}
              </Flex>
            </Card>
          </div>
        </div>
      </div>
    </Modal>
  )
}

export default InvoicePosModal
