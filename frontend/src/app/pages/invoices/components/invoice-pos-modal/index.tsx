import { useEffect, useRef, useState } from 'react'
import {
  Alert,
  Button,
  Card,
  Combobox,
  DataTable,
  Dialog,
  Field,
  Icon,
  IconButton,
  Input,
  Money,
  NumberInput,
  parseVnNumber,
  SegmentedControl,
  Select,
  StateView,
  Tag,
  TransactionSummary,
  type DataColumn
} from '@/shared/design-system'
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
import { formatNumber } from '@/shared/utils/number.util'
import useCustomerOptions from '../../hooks/use-customer-options'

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

// Phần chung giữa Customer (gợi ý tìm kiếm) và CustomerPos (khách đã tra cứu) để ô chọn hiển thị được cả hai
interface CustomerOption {
  id: number
  name: string
  phone: string | null
}

const CUSTOMER_GROUP_LABELS: Record<CustomerPos['customerGroup'], string> = {
  RETAIL: 'Khách lẻ',
  WHOLESALE: 'Khách buôn',
  VIP: 'Khách VIP'
}

const PAYMENT_OPTIONS: { value: InvoicePaymentMethod; label: string }[] = [
  { value: 'CASH', label: 'Tiền mặt' },
  { value: 'TRANSFER', label: 'Chuyển khoản QR' }
]

const customerLabel = (customer: CustomerOption) =>
  customer.phone ? `${customer.name} · ${customer.phone}` : customer.name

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

interface PosCustomerPickerProps {
  value: CustomerOption | null
  loading: boolean
  onPick: (customer: CustomerOption | null) => void
}

// Tách riêng để chỉ nạp danh sách khách khi POS đang mở (Dialog đóng thì không render thân), không gọi API ngay lúc vào trang
const PosCustomerPicker = ({ value, loading, onPick }: PosCustomerPickerProps) => {
  const { customers, isLoading, searchCustomers } = useCustomerOptions()
  // Tra cứu POS theo số điện thoại nên chỉ gợi ý khách đã có SĐT
  const options: CustomerOption[] = customers.filter((customer) => Boolean(customer.phone))

  return (
    <Combobox<CustomerOption>
      aria-label='Khách hàng'
      value={value}
      onChange={onPick}
      options={options}
      getLabel={customerLabel}
      getKey={(customer) => customer.id}
      onSearch={searchCustomers}
      loading={isLoading || loading}
      placeholder='Tìm theo tên hoặc số điện thoại'
      disabled={loading}
    />
  )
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
  // Khách đang chọn trong ô tìm kiếm; `customer` chỉ có sau khi tra cứu POS thành công
  const [customerOption, setCustomerOption] = useState<CustomerOption | null>(null)
  const [customer, setCustomer] = useState<CustomerPos | null>(null)
  const [isCustomerLoading, setIsCustomerLoading] = useState(false)
  const [customerError, setCustomerError] = useState<string | null>(null)
  const [paymentMethod, setPaymentMethod] = useState<InvoicePaymentMethod>('CASH')
  const [isSubmitting, setIsSubmitting] = useState(false)
  // Tăng để các ô số lượng hiển thị lại từ giỏ, bỏ chữ gõ sai sau khi đã quy về 1
  const [quantityResetKey, setQuantityResetKey] = useState(0)
  // Câu lỗi của ô CK theo từng dòng (variant id) khi chữ gõ không hợp lệ; còn lỗi thì khóa nút thu tiền
  const [discountErrors, setDiscountErrors] = useState<Record<number, string>>({})

  const barcodeInputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (!open) return
    setBarcode('')
    setCart([])
    setDiscountErrors({})
    setCustomerOption(null)
    setCustomer(null)
    setCustomerError(null)
    setPaymentMethod('CASH')
    setWarehouseId(undefined)
  }, [open])

  // Kho mặc định chỉ được nạp sau khi danh sách kho tải xong; không ghi đè kho người dùng đã chọn
  useEffect(() => {
    if (open && defaultWarehouse) setWarehouseId((current) => current ?? defaultWarehouse.id)
  }, [open, defaultWarehouse])

  // Focus ô barcode khi mở POS và sau mỗi lần quét. Ô bị khóa trong lúc tra cứu nên phải đợi mở khóa mới focus được.
  // (Bỏ hẹn giờ 150 ms của bản Ant Design: Dialog không có hiệu ứng mở, hẹn giờ còn cướp focus nếu người dùng bấm ô khác ngay)
  useEffect(() => {
    if (open && !isScanning) barcodeInputRef.current?.focus()
  }, [open, isScanning])

  const handleScan = async () => {
    const keyword = barcode.trim()
    if (!keyword) return
    if (!warehouseId) {
      showError('Vui lòng chọn kho bán hàng')
      return
    }

    setIsScanning(true)
    try {
      // tồn kho phụ thuộc kho đang bán nên phải gửi kèm warehouseId
      const response = await productService.getVariantPos(keyword, warehouseId)
      const variant = response.data.data
      setCart((current) => {
        const existing = current.find((line) => line.variant.id === variant.id)
        if (existing) {
          // cập nhật cả variant để tồn kho hiển thị theo lần quét mới nhất
          return current.map((line) =>
            line.variant.id === variant.id ? { ...line, variant, quantity: line.quantity + 1 } : line
          )
        }
        return [...current, { variant, quantity: 1, discountRate: null }]
      })
      setBarcode('')
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setIsScanning(false)
    }
  }

  const handleLookupCustomer = async (phoneInput: string) => {
    const phone = phoneInput.trim()
    if (!phone) {
      setCustomerError('Vui lòng nhập số điện thoại khách hàng')
      return
    }

    setIsCustomerLoading(true)
    setCustomerError(null)
    try {
      const response = await customerService.getPos(phone)
      setCustomer(response.data.data)
    } catch (error) {
      setCustomer(null)
      setCustomerOption(null)
      setCustomerError(getErrorMessage(error))
    } finally {
      setIsCustomerLoading(false)
    }
  }

  const clearCustomer = () => {
    setCustomer(null)
    setCustomerOption(null)
    setCustomerError(null)
  }

  const handlePickCustomer = (option: CustomerOption | null) => {
    if (!option) {
      clearCustomer()
      return
    }
    setCustomerOption(option)
    void handleLookupCustomer(option.phone ?? '')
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
        line.variant.id === variantId
          ? {
              ...line,
              // Gõ vượt trần thì hạ về trần (như ô cũ của Ant Design), không để dòng âm thầm dùng chiết khấu mặc định
              discountRate:
                value === null
                  ? null
                  : Math.min(Math.max(0, Number(value)), Math.min(50, line.variant.maxDiscountRate ?? 50))
            }
          : line
      )
    )
  }

  const setDiscountError = (variantId: number, message: string | null) => {
    setDiscountErrors((current) => {
      if ((current[variantId] ?? null) === message) return current
      const next = { ...current }
      if (message === null) delete next[variantId]
      else next[variantId] = message
      return next
    })
  }

  const removeLine = (variantId: number) => {
    setCart((current) => current.filter((line) => line.variant.id !== variantId))
    setDiscountError(variantId, null)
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

  // Tồn kho lấy tại lúc quét sản phẩm theo kho đang bán; vượt tồn chỉ cảnh báo (tag vàng + Alert), không chặn bán
  const overStockLines = cart.filter((line) => Number(line.quantity) > Number(line.variant.instock))

  const columns: DataColumn<CartLine>[] = [
    {
      key: 'variant',
      title: 'Sản phẩm',
      render: (line) => {
        return (
          <div className='min-w-0 py-1'>
            <div className='text-text-strong font-medium'>{line.variant.variantName}</div>
            <div className='text-text-secondary text-xs'>
              <span className='sb-mono'>{line.variant.sku}</span> · {line.variant.unit}
            </div>
            <div className='text-text-muted text-xs'>
              Trần chiết khấu {Math.min(50, line.variant.maxDiscountRate ?? 50)}%
              {Number(line.variant.taxRate ?? 0) > 0 && ` · VAT ${Number(line.variant.taxRate)}%`}
            </div>
          </div>
        )
      }
    },
    {
      key: 'salePrice',
      title: 'Đơn giá',
      width: 110,
      align: 'num',
      render: (line) => <Money value={Number(line.variant.salePrice)} />
    },
    {
      key: 'quantity',
      title: 'SL',
      width: 88,
      render: (line) => (
        <NumberInput
          size='sm'
          min={1}
          value={line.quantity}
          resetKey={quantityResetKey}
          // Ô trống/gõ sai giữa chừng thì chưa đổi giỏ, để người dùng xóa đi gõ lại không bị nhảy về 1
          onChange={(value) => {
            if (value !== null) updateQuantity(line.variant.id, value)
          }}
          // Rời ô mà vẫn trống, sai hoặc bằng 0 thì quy về 1 như logic cũ của updateQuantity
          onBlur={(event) => {
            const typed = parseVnNumber(event.target.value)
            if (typed === null || typed < 1) {
              updateQuantity(line.variant.id, null)
              setQuantityResetKey((key) => key + 1)
            }
          }}
          aria-label='Số lượng'
        />
      )
    },
    {
      key: 'discountRate',
      title: 'CK (%)',
      // Đủ cho "12,25 %" (2 chữ số thập phân) mà không cắt chữ
      width: 104,
      render: (line) => (
        <NumberInput
          size='sm'
          min={0}
          decimals={2}
          value={line.discountRate}
          placeholder={defaultDiscountRate !== null ? String(defaultDiscountRate) : '0'}
          // Gõ dở hoặc gõ sai (null) thì dòng giữ chiết khấu hợp lệ trước đó, không về mức mặc định
          onChange={(value) => {
            if (value !== null) updateDiscountRate(line.variant.id, value)
          }}
          onInvalidChange={(message) => setDiscountError(line.variant.id, message)}
          // Chỉ khi rời ô mà ô trống thì dòng mới quay về chiết khấu mặc định
          onBlur={(event) => {
            if (!event.target.value.trim()) updateDiscountRate(line.variant.id, null)
          }}
          suffix='%'
          aria-label='Chiết khấu phần trăm'
        />
      )
    },
    {
      key: 'lineTotal',
      title: 'Thành tiền',
      width: 120,
      align: 'num',
      render: (line) => <Money value={calculateLine(line, defaultDiscountRate).lineTotal} strong />
    },
    {
      key: 'remove',
      title: '',
      width: 44,
      align: 'right',
      render: (line) => (
        <IconButton
          icon='delete'
          label='Xóa dòng hàng'
          size='sm'
          variant='danger-ghost'
          tooltip={false}
          onClick={() => removeLine(line.variant.id)}
        />
      )
    }
  ]

  const discountErrorLines = cart.filter((line) => discountErrors[line.variant.id])
  const hasDiscountError = discountErrorLines.length > 0

  const handleSubmit = async () => {
    if (hasDiscountError) return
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
    <Dialog
      open={open}
      onClose={onCancel}
      size='xl'
      icon='shopping-cart'
      title='Bán hàng tại quầy'
      description='Quét barcode, chọn khách hàng và thu tiền'
      footer={
        <>
          <div className='mr-auto'>
            <div className='text-text-muted text-xs'>Tổng thanh toán</div>
            <Money value={totals.total} strong className='text-text-link text-xl' />
          </div>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Đóng
          </Button>
          <Button
            variant='primary'
            icon='shopping-cart'
            loading={isSubmitting}
            disabled={cart.length === 0 || hasDiscountError}
            onClick={() => void handleSubmit()}
          >
            {submitLabel}
          </Button>
        </>
      }
    >
      <div className='flex flex-col gap-4'>
        {warehouseError && (
          <Alert tone='warning' title='Không tải được danh sách kho'>
            {warehouseError}
          </Alert>
        )}

        <div className='grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px]'>
          <div className='flex min-w-0 flex-col gap-4'>
            <Card title='Quét sản phẩm'>
              <div className='flex gap-2'>
                <Input
                  ref={barcodeInputRef}
                  data-autofocus
                  className='flex-1'
                  icon='barcode'
                  aria-label='Barcode hoặc SKU'
                  value={barcode}
                  onChange={(event) => setBarcode(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter') void handleScan()
                  }}
                  clearable
                  onClear={() => setBarcode('')}
                  placeholder='Quét hoặc nhập barcode / SKU rồi nhấn Enter'
                  disabled={isScanning}
                />
                <IconButton
                  icon='search'
                  label='Thêm sản phẩm vào giỏ'
                  variant='secondary'
                  loading={isScanning}
                  onClick={() => void handleScan()}
                />
              </div>
            </Card>

            <Card
              flush
              title='Giỏ hàng'
              actions={
                <Tag tone='info'>
                  {cart.length} dòng · {formatNumber(totalQuantity)} SP
                </Tag>
              }
            >
              <DataTable<CartLine>
                rowKey={(line) => line.variant.id}
                columns={columns}
                rows={cart}
                compact
                stickyHeader={false}
                empty={
                  <StateView
                    kind='empty'
                    compact
                    icon='barcode'
                    title='Chưa có sản phẩm nào. Hãy quét barcode để thêm.'
                  />
                }
              />
              {overStockLines.length > 0 && (
                <div className='border-border-subtle border-t px-[18px] py-3' role='status'>
                  <Alert tone='warning' title={`${overStockLines.length} sản phẩm bán vượt tồn kho`}>
                    <ul className='m-0 flex list-none flex-col gap-0.5 p-0'>
                      {overStockLines.map((line) => (
                        <li key={line.variant.id}>
                          <span className='text-text-strong font-medium'>{line.variant.variantName}</span>: tồn{' '}
                          {formatNumber(Number(line.variant.instock))} {line.variant.unit}
                        </li>
                      ))}
                    </ul>
                  </Alert>
                </div>
              )}
              {hasDiscountError && (
                <div className='border-border-subtle flex flex-col gap-1 border-t px-[18px] py-2' role='alert'>
                  {discountErrorLines.map((line) => (
                    <span key={line.variant.id} className='sb-field__error'>
                      <Icon name='exclamation-circle' size={12} />
                      Chiết khấu dòng {line.variant.variantName}: {discountErrors[line.variant.id]}
                    </span>
                  ))}
                </div>
              )}
            </Card>
          </div>

          <div className='flex flex-col gap-4'>
            <Card title='Khách hàng'>
              <div className='flex flex-col gap-2'>
                <PosCustomerPicker value={customerOption} loading={isCustomerLoading} onPick={handlePickCustomer} />
                {customer ? (
                  <>
                    <div className='flex items-center justify-between gap-2'>
                      <span className='text-text-strong truncate font-semibold'>{customer.name}</span>
                      <Button size='sm' variant='link' onClick={clearCustomer}>
                        Bỏ chọn
                      </Button>
                    </div>
                    <div className='text-text-secondary text-sm'>{customer.phone || 'Chưa có SĐT'}</div>
                    <div className='flex flex-wrap gap-2'>
                      <Tag tone='info'>{CUSTOMER_GROUP_LABELS[customer.customerGroup]}</Tag>
                      <Tag tone='warning'>{formatNumber(customer.point)} điểm</Tag>
                      <Tag tone='ai'>
                        CK mặc định {customer.defaultDiscountRate === null ? 0 : Number(customer.defaultDiscountRate)}%
                      </Tag>
                    </div>
                    {hasDiscountConflict && (
                      <Alert tone='warning' title='Chiết khấu nhóm vượt trần sản phẩm'>
                        Một số sản phẩm có trần chiết khấu thấp hơn mức mặc định của nhóm. Hãy nhập chiết khấu thủ công
                        cho các dòng đó.
                      </Alert>
                    )}
                  </>
                ) : (
                  <span className='text-text-muted text-xs'>Bỏ trống nếu bán cho khách lẻ không tích điểm.</span>
                )}
                {customerError && <Alert tone='danger' title={customerError} />}
              </div>
            </Card>

            <Card title='Thông tin bán hàng'>
              <div className='flex flex-col gap-3'>
                <Field label='Kho bán' htmlFor='pos-warehouse'>
                  <Select
                    id='pos-warehouse'
                    value={warehouseId ?? ''}
                    onChange={(event) => setWarehouseId(event.target.value ? Number(event.target.value) : undefined)}
                    disabled={isWarehouseLoading}
                    placeholder='Chọn kho bán'
                    options={warehouses.map((warehouse) => ({
                      value: warehouse.id,
                      label: warehouse.isDefault ? `${warehouse.name} (mặc định)` : warehouse.name
                    }))}
                  />
                </Field>

                <Field label='Hình thức thanh toán'>
                  <SegmentedControl
                    block
                    ariaLabel='Hình thức thanh toán'
                    value={paymentMethod}
                    onChange={(value) => setPaymentMethod(value as InvoicePaymentMethod)}
                    options={PAYMENT_OPTIONS}
                  />
                </Field>
              </div>
            </Card>

            <Card title='Tổng kết'>
              <TransactionSummary
                lines={[
                  { label: 'Tiền hàng', value: totals.subtotal },
                  { label: 'Chiết khấu', value: -totals.discount },
                  { label: 'Thuế GTGT', value: totals.tax }
                ]}
                total={{ label: 'Khách phải trả', value: totals.total }}
                meta={
                  customer ? (
                    <span className='text-[color:var(--money-positive)]'>
                      Khách sẽ được cộng {formatNumber(earnedPoints)} điểm tích lũy.
                    </span>
                  ) : undefined
                }
              />
            </Card>
          </div>
        </div>
      </div>
    </Dialog>
  )
}

export default InvoicePosModal
