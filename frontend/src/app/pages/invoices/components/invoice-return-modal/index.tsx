import { useEffect, useState } from 'react'
import {
  Alert,
  Button,
  Card,
  DataTable,
  DescriptionList,
  Dialog,
  Field,
  Icon,
  Money,
  NumberInput,
  StateView,
  Tag,
  Textarea,
  TransactionSummary,
  useConfirm,
  type DataColumn
} from '@/shared/design-system'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import invoiceService from '@/shared/services/invoice.service'
import type {
  CreateInvoiceReturnRequest,
  InvoiceDetail,
  ReturnableInvoice,
  ReturnableItem
} from '@/shared/types/invoice.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatNumber } from '@/shared/utils/number.util'

interface InvoiceReturnModalProps {
  /** Hóa đơn bán đang lập phiếu trả; null = đóng modal */
  source: { id: number; code: string } | null
  onCancel: () => void
  onCreated: (invoice: InvoiceDetail) => void
}

interface ReturnLineCalculation {
  subtotal: number
  discount: number
  tax: number
  total: number
}

const EMPTY_CALCULATION: ReturnLineCalculation = { subtotal: 0, discount: 0, tax: 0, total: 0 }

// Cùng công thức với backend: tính và làm tròn trên từng dòng trước khi cộng tổng
const calculateLine = (item: ReturnableItem, quantity: number): ReturnLineCalculation => {
  if (quantity <= 0) return EMPTY_CALCULATION

  const subtotal = Math.round(Number(item.unitPrice) * quantity)
  const discount = Math.round((subtotal * Number(item.discountRate)) / 100)
  const taxable = subtotal - discount
  const tax = Math.round((taxable * Number(item.taxRate)) / 100)

  return { subtotal, discount, tax, total: taxable + tax }
}

const InvoiceReturnModal = ({ source, onCancel, onCreated }: InvoiceReturnModalProps) => {
  const { showSuccess, showError } = useNotificationHook()
  const confirm = useConfirm()

  const [returnable, setReturnable] = useState<ReturnableInvoice | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const [quantities, setQuantities] = useState<Record<number, number>>({})
  // Câu lỗi của ô số lượng theo từng dòng khi chữ gõ không hợp lệ; còn lỗi thì khóa nút tạo phiếu
  const [quantityErrors, setQuantityErrors] = useState<Record<number, string>>({})
  const [quantityResetKey, setQuantityResetKey] = useState(0)
  const [reason, setReason] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  const sourceId = source?.id

  useEffect(() => {
    if (!sourceId) return

    let isCancelled = false
    setIsLoading(true)
    setLoadError(null)
    setReturnable(null)
    setQuantities({})
    setQuantityErrors({})
    setReason('')

    const fetchReturnable = async () => {
      try {
        const response = await invoiceService.getReturnable(sourceId)
        if (isCancelled) return

        const data = response.data.data
        const next: Record<number, number> = {}
        data.items.forEach((item) => {
          next[item.invoiceItemId] = 0
        })
        setReturnable(data)
        setQuantities(next)
      } catch (error) {
        if (!isCancelled) setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchReturnable()
    return () => {
      isCancelled = true
    }
  }, [sourceId, reloadKey])

  const items = returnable?.items ?? []
  const returnableLines = items.filter((item) => item.returnableQuantity > 0)
  const selectedLines = items.filter((item) => (quantities[item.invoiceItemId] ?? 0) > 0)
  const selectedQuantity = selectedLines.reduce((sum, item) => sum + (quantities[item.invoiceItemId] ?? 0), 0)
  const fullyReturned = returnable !== null && returnableLines.length === 0
  const hasQuantityError = Object.keys(quantityErrors).length > 0
  const isAllSelected =
    returnableLines.length > 0 &&
    returnableLines.every((item) => quantities[item.invoiceItemId] === item.returnableQuantity)

  const totals = selectedLines.reduce((accumulator, item) => {
    const calculated = calculateLine(item, quantities[item.invoiceItemId] ?? 0)
    return {
      subtotal: accumulator.subtotal + calculated.subtotal,
      discount: accumulator.discount + calculated.discount,
      tax: accumulator.tax + calculated.tax,
      total: accumulator.total + calculated.total
    }
  }, EMPTY_CALCULATION)

  const updateQuantity = (item: ReturnableItem, value: number | null) => {
    // Đang gõ dở / gõ sai: giữ số hợp lệ trước đó, không nhảy về 0
    if (value === null) return
    const capped = Math.min(Math.max(0, value), Number(item.returnableQuantity))
    setQuantities((current) =>
      current[item.invoiceItemId] === capped ? current : { ...current, [item.invoiceItemId]: capped }
    )
  }

  const setQuantityError = (invoiceItemId: number, message: string | null) => {
    setQuantityErrors((current) => {
      if ((current[invoiceItemId] ?? null) === message) return current
      const next = { ...current }
      if (message === null) delete next[invoiceItemId]
      else next[invoiceItemId] = message
      return next
    })
  }

  const applyQuantityToAll = (resolve: (item: ReturnableItem) => number) => {
    const next: Record<number, number> = {}
    items.forEach((item) => {
      next[item.invoiceItemId] = resolve(item)
    })
    setQuantities(next)
    setQuantityErrors({})
    setQuantityResetKey((key) => key + 1)
  }

  const columns: DataColumn<ReturnableItem>[] = [
    {
      key: 'variantName',
      title: 'Sản phẩm',
      render: (item) => (
        <div className='min-w-0 py-1'>
          <div className='text-text-strong font-medium'>{item.variantName ?? 'Sản phẩm đã xóa'}</div>
          <div className='text-text-secondary text-xs'>
            <span className='sb-mono'>{item.sku ?? '—'}</span>
            {item.unitName ? ` · ${item.unitName}` : ''}
          </div>
          <div className='text-text-muted text-xs'>
            Đã bán {formatNumber(Number(item.soldQuantity))} · Đã trả {formatNumber(Number(item.returnedQuantity))}
          </div>
        </div>
      )
    },
    {
      key: 'unitPrice',
      title: 'Đơn giá',
      width: 110,
      align: 'num',
      render: (item) => <Money value={Number(item.unitPrice)} />
    },
    {
      key: 'returnableQuantity',
      title: 'Còn lại',
      width: 88,
      align: 'num',
      render: (item) => (
        <span className={item.returnableQuantity <= 0 ? 'text-text-muted' : 'text-text-strong font-semibold'}>
          {formatNumber(Number(item.returnableQuantity))}
        </span>
      )
    },
    {
      key: 'quantity',
      title: 'SL trả',
      width: 104,
      render: (item) => (
        <NumberInput
          size='sm'
          min={0}
          decimals={3}
          value={quantities[item.invoiceItemId] ?? 0}
          resetKey={quantityResetKey}
          disabled={item.returnableQuantity <= 0}
          onChange={(value) => updateQuantity(item, value)}
          onInvalidChange={(message) => setQuantityError(item.invoiceItemId, message)}
          // Ô trống khi rời ô thì quy về 0 và hiện lại số 0, không để ô trống lệch với tổng đang tính
          onBlur={(event) => {
            if (!event.target.value.trim()) {
              updateQuantity(item, 0)
              setQuantityResetKey((key) => key + 1)
            }
          }}
          aria-label={`Số lượng trả ${item.sku ?? item.variantName ?? ''}`}
        />
      )
    },
    {
      key: 'refund',
      title: 'Hoàn tiền',
      width: 126,
      align: 'num',
      render: (item) => {
        const quantity = quantities[item.invoiceItemId] ?? 0
        if (quantity <= 0) return <span className='text-text-muted'>—</span>
        return <Money value={calculateLine(item, quantity).total} strong />
      }
    }
  ]

  const errorLines = items.filter((item) => quantityErrors[item.invoiceItemId])

  const handleSubmit = async () => {
    if (!returnable || selectedLines.length === 0 || hasQuantityError) return

    const ok = await confirm({
      title: 'Xác nhận lập phiếu trả hàng?',
      description: (
        <>
          Hoàn lại <Money value={totals.total} /> cho {selectedLines.length} dòng hàng. Tồn kho sẽ được cộng lại và điểm
          tích lũy của khách bị trừ tương ứng.
        </>
      ),
      confirmText: 'Tạo phiếu trả hàng',
      cancelText: 'Kiểm tra lại',
      tone: 'warning'
    })
    if (!ok) return

    const payload: CreateInvoiceReturnRequest = {
      originalInvoiceId: returnable.invoiceId,
      reason: reason.trim() || null,
      items: selectedLines.map((item) => ({
        invoiceItemId: item.invoiceItemId,
        quantity: quantities[item.invoiceItemId] ?? 0
      }))
    }

    setIsSubmitting(true)
    try {
      const response = await invoiceService.createReturn(payload)
      showSuccess(response.data.message)
      onCreated(response.data.data)
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <Dialog
      open={Boolean(source)}
      onClose={() => {
        if (!isSubmitting) onCancel()
      }}
      size='xl'
      icon='undo'
      title='Trả hàng'
      description={
        source ? (
          <>
            Lập phiếu trả cho hóa đơn <span className='sb-mono font-semibold'>{source.code}</span>
          </>
        ) : (
          'Chọn sản phẩm khách trả lại'
        )
      }
      closeOnBackdrop={false}
      footer={
        <>
          {returnable && !fullyReturned && !loadError && (
            <div className='mr-auto'>
              <div className='text-text-muted text-xs'>Tổng hoàn khách</div>
              <Money value={totals.total} strong className='text-text-link text-xl' />
            </div>
          )}
          <Button onClick={onCancel} disabled={isSubmitting}>
            Đóng
          </Button>
          {returnable && !fullyReturned && !loadError && (
            <Button
              variant='primary'
              icon='undo'
              loading={isSubmitting}
              disabled={selectedLines.length === 0 || hasQuantityError}
              onClick={() => void handleSubmit()}
            >
              Tạo phiếu trả hàng
            </Button>
          )}
        </>
      }
    >
      <div className='flex flex-col gap-4'>
        {isLoading && <StateView kind='loading' title='Đang tải hàng có thể trả...' />}

        {!isLoading && loadError && (
          <Alert
            tone='danger'
            title='Không tải được thông tin trả hàng'
            actions={
              <Button size='sm' onClick={() => setReloadKey((key) => key + 1)}>
                Thử lại
              </Button>
            }
          >
            {loadError}
          </Alert>
        )}

        {!isLoading && !loadError && fullyReturned && (
          <StateView
            kind='empty'
            icon='check-circle'
            title='Hóa đơn đã được trả hết'
            description='Không còn sản phẩm nào có thể trả lại. Xem lịch sử trả hàng trong chi tiết hóa đơn.'
          />
        )}

        {!isLoading && !loadError && returnable && !fullyReturned && (
          <div className='grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px]'>
            <Card
              flush
              title='Hàng trả lại'
              icon='undo'
              actions={
                <div className='flex items-center gap-2'>
                  <Tag tone={selectedLines.length > 0 ? 'attention' : 'neutral'}>
                    {selectedLines.length} dòng · {formatNumber(selectedQuantity)} SP
                  </Tag>
                  <Button
                    size='sm'
                    variant='link'
                    disabled={returnableLines.length === 0 || isAllSelected}
                    onClick={() => applyQuantityToAll((item) => Number(item.returnableQuantity))}
                  >
                    Trả hết
                  </Button>
                  <Button
                    size='sm'
                    variant='ghost'
                    disabled={selectedLines.length === 0}
                    onClick={() => applyQuantityToAll(() => 0)}
                  >
                    Bỏ chọn
                  </Button>
                </div>
              }
            >
              <DataTable<ReturnableItem>
                rowKey='invoiceItemId'
                columns={columns}
                rows={items}
                compact
                stickyHeader={false}
                empty={<StateView kind='empty' compact title='Hóa đơn chưa có dòng hàng nào' />}
              />

              {errorLines.length > 0 && (
                <div className='border-border-subtle flex flex-col gap-1 border-t px-[18px] py-2' role='alert'>
                  {errorLines.map((item) => (
                    <span key={item.invoiceItemId} className='sb-field__error'>
                      <Icon name='exclamation-circle' size={12} />
                      Số lượng trả {item.variantName ?? item.sku}: {quantityErrors[item.invoiceItemId]}
                    </span>
                  ))}
                </div>
              )}
            </Card>

            <div className='flex flex-col gap-4'>
              <Card title='Hóa đơn gốc' icon='file-text'>
                <DescriptionList
                  layout='rows'
                  items={[
                    {
                      label: 'Mã hóa đơn',
                      value: <span className='sb-mono text-text-strong font-semibold'>{returnable.code}</span>
                    },
                    { label: 'Khách hàng', value: returnable.customerName || 'Khách lẻ' },
                    { label: 'Kho nhận lại', value: returnable.warehouseName || '—' }
                  ]}
                />
              </Card>

              <Card title='Lý do trả hàng' icon='comment'>
                <Field hint={`${reason.length}/500 ký tự`}>
                  <Textarea
                    rows={4}
                    maxLength={500}
                    value={reason}
                    onChange={(event) => setReason(event.target.value)}
                    placeholder='Ví dụ: khách đổi size, sản phẩm bị lỗi...'
                    aria-label='Lý do trả hàng'
                  />
                </Field>
              </Card>

              <Card title='Hoàn tiền' icon='money-collect'>
                <TransactionSummary
                  lines={[
                    { label: 'Tiền hàng', value: totals.subtotal },
                    { label: 'Chiết khấu', value: -totals.discount },
                    { label: 'Thuế GTGT', value: totals.tax }
                  ]}
                  total={{ label: 'Tổng hoàn khách', value: totals.total }}
                  meta={
                    selectedLines.length > 0
                      ? `${selectedLines.length} dòng · ${formatNumber(selectedQuantity)} sản phẩm`
                      : 'Chưa chọn sản phẩm nào'
                  }
                />
                {selectedLines.length > 0 && (
                  <div className='text-text-muted mt-2 text-xs'>Thuế suất và chiết khấu giữ đúng theo hóa đơn gốc.</div>
                )}
              </Card>
            </div>
          </div>
        )}
      </div>
    </Dialog>
  )
}

export default InvoiceReturnModal
