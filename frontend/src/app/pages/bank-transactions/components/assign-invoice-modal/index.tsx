import { useEffect, useMemo, useState } from 'react'
import {
  Alert,
  Button,
  Checkbox,
  DataTable,
  DateText,
  Dialog,
  Field,
  Money,
  Radio,
  SearchInput,
  StateView,
  StatusBadge,
  Textarea,
  formatMoney,
  type DataColumn
} from '@/shared/design-system'
import invoiceService from '@/shared/services/invoice.service'
import type { AssignInvoicePayload, BankTransactionSummary } from '@/shared/types/bank-transaction.type'
import type { InvoiceSummary } from '@/shared/types/invoice.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { isAmountMismatch, transactionLabel } from '../../bank-transaction.util'

interface AssignInvoiceModalProps {
  transaction: BankTransactionSummary | null
  isSubmitting: boolean
  onCancel: () => void
  onSubmit: (payload: AssignInvoicePayload) => Promise<boolean>
}

const NOTE_MAX_LENGTH = 500

const AssignInvoiceModal = ({ transaction, isSubmitting, onCancel, onSubmit }: AssignInvoiceModalProps) => {
  const [invoices, setInvoices] = useState<InvoiceSummary[]>([])
  const [selectedInvoice, setSelectedInvoice] = useState<InvoiceSummary | null>(null)
  const [keyword, setKeyword] = useState('')
  const [acceptAmountMismatch, setAcceptAmountMismatch] = useState(false)
  const [note, setNote] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    if (!transaction) return

    let isCancelled = false
    setSelectedInvoice(null)
    setKeyword('')
    setAcceptAmountMismatch(false)
    setNote('')
    setLoadError(null)
    setIsLoading(true)

    const fetchInvoices = async () => {
      try {
        const response = await invoiceService.getList(0, 100, { paymentMethod: 'TRANSFER' })
        if (isCancelled) return
        setInvoices(response.data.data.content.filter((invoice) => invoice.status !== 'CANCELLED'))
      } catch (error) {
        if (!isCancelled) setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchInvoices()
    return () => {
      isCancelled = true
    }
  }, [transaction, reloadKey])

  const filteredInvoices = useMemo(() => {
    const normalizedKeyword = keyword.trim().toLowerCase()
    if (!normalizedKeyword) return invoices

    return invoices.filter((invoice) =>
      [invoice.code, invoice.customerName, invoice.customerPhone]
        .filter(Boolean)
        .some((value) => value?.toLowerCase().includes(normalizedKeyword))
    )
  }, [invoices, keyword])

  const transactionAmount = transaction ? Number(transaction.amount) : 0
  const selectedTotal = selectedInvoice ? Number(selectedInvoice.totalAmount) : null
  const difference = selectedTotal !== null && transaction ? transactionAmount - selectedTotal : null
  const isMismatch = isAmountMismatch(difference)
  const canSubmit =
    Boolean(selectedInvoice) && !isSubmitting && (!isMismatch || (acceptAmountMismatch && note.trim().length > 0))

  const handleSubmit = async () => {
    if (!selectedInvoice || !canSubmit) return

    await onSubmit({
      invoiceId: selectedInvoice.id,
      acceptAmountMismatch: isMismatch ? acceptAmountMismatch : false,
      note: note.trim() || undefined
    })
  }

  const handleClose = () => {
    if (!isSubmitting) onCancel()
  }

  // Backend chỉ nhận một invoiceId nên chọn bằng radio (một hóa đơn), không dùng checkbox chọn nhiều
  const columns: DataColumn<InvoiceSummary>[] = [
    {
      key: 'select',
      title: <span className='sr-only'>Chọn</span>,
      width: 44,
      render: (invoice) => (
        <Radio
          name='assign-invoice'
          value={String(invoice.id)}
          checked={selectedInvoice?.id === invoice.id}
          onChange={() => setSelectedInvoice(invoice)}
          label={<span className='sr-only'>Chọn hóa đơn {invoice.code}</span>}
        />
      )
    },
    {
      key: 'code',
      title: 'Mã hóa đơn',
      width: 140,
      render: (invoice) => <span className='sb-mono text-text-strong font-semibold'>{invoice.code}</span>
    },
    {
      key: 'customer',
      title: 'Khách hàng',
      render: (invoice) => (
        <div className='min-w-0'>
          <div className='text-text-strong truncate text-sm font-medium'>{invoice.customerName || 'Khách lẻ'}</div>
          <div className='text-text-muted text-xs'>{invoice.customerPhone || 'Chưa có SĐT'}</div>
        </div>
      )
    },
    {
      key: 'createdAt',
      title: 'Thời gian',
      width: 140,
      render: (invoice) => <DateText value={invoice.createdAt} mode='datetime' className='text-text-secondary' />
    },
    {
      key: 'totalAmount',
      title: 'Tổng tiền',
      width: 130,
      align: 'num',
      render: (invoice) => <Money value={Number(invoice.totalAmount)} strong />
    },
    {
      key: 'status',
      title: 'Trạng thái',
      width: 135,
      render: (invoice) => <StatusBadge kind='invoice' status={invoice.status} />
    }
  ]

  return (
    <Dialog
      open={Boolean(transaction)}
      onClose={handleClose}
      size='lg'
      icon='swap'
      title='Gán giao dịch với hóa đơn'
      description={
        transaction ? (
          <>
            Giao dịch <span className='sb-mono'>{transactionLabel(transaction)}</span> ·{' '}
            {formatMoney(transactionAmount)}
          </>
        ) : undefined
      }
      footer={
        <>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button variant='primary' onClick={handleSubmit} loading={isSubmitting} disabled={!canSubmit}>
            Gán hóa đơn
          </Button>
        </>
      }
    >
      <div className='flex flex-col gap-4'>
        <Alert tone='info' title='Chỉ hiển thị hóa đơn chuyển khoản chưa hủy (tối đa 100 hóa đơn gần nhất).'>
          Hóa đơn đang chờ thanh toán sẽ được xác nhận tự động khi gán giao dịch phù hợp.
        </Alert>

        <SearchInput
          value={keyword}
          onChange={setKeyword}
          aria-label='Tìm hóa đơn'
          placeholder='Tìm theo mã hóa đơn, tên khách hàng hoặc số điện thoại'
        />

        {loadError ? (
          <Alert
            tone='danger'
            title='Không tải được danh sách hóa đơn'
            actions={
              <Button size='sm' onClick={() => setReloadKey((key) => key + 1)}>
                Thử lại
              </Button>
            }
          >
            {loadError}
          </Alert>
        ) : (
          <div className='rounded-card border-border-subtle overflow-hidden border'>
            <DataTable<InvoiceSummary>
              rowKey='id'
              columns={columns}
              rows={filteredInvoices}
              loading={isLoading}
              compact
              maxHeight={320}
              selected={selectedInvoice ? [selectedInvoice.id] : []}
              onRowClick={setSelectedInvoice}
              empty={<StateView kind='empty' compact title='Không có hóa đơn chuyển khoản phù hợp' />}
            />
          </div>
        )}

        {/* Số tiền hóa đơn đã chọn so với số tiền giao dịch */}
        <dl
          data-testid='assign-amount-summary'
          className='rounded-card border-border-subtle bg-surface-subtle grid grid-cols-3 gap-3 border px-4 py-3 text-sm'
        >
          <div>
            <dt className='text-text-muted text-xs'>Số tiền giao dịch</dt>
            <dd>
              <Money value={transactionAmount} strong />
            </dd>
          </div>
          <div>
            <dt className='text-text-muted text-xs'>Hóa đơn đã chọn</dt>
            <dd>
              {selectedInvoice ? (
                <>
                  <Money value={selectedTotal} strong />
                  <span className='sb-mono text-text-muted ml-1 text-xs'>{selectedInvoice.code}</span>
                </>
              ) : (
                '—'
              )}
            </dd>
          </div>
          <div>
            <dt className='text-text-muted text-xs'>Chênh lệch</dt>
            <dd>{difference === null ? '—' : <Money value={difference} tone='auto' signed strong />}</dd>
          </div>
        </dl>

        {selectedInvoice && isMismatch && difference !== null && (
          <Alert
            tone='warning'
            title={`Số tiền lệch ${formatMoney(Math.abs(difference))} so với hóa đơn ${selectedInvoice.code}`}
          >
            <Checkbox
              checked={acceptAmountMismatch}
              onChange={(event) => setAcceptAmountMismatch(event.target.checked)}
              label='Tôi chấp nhận gán dù số tiền lệch và sẽ ghi rõ lý do'
            />
          </Alert>
        )}

        {selectedInvoice && !isMismatch && (
          <Alert tone='success' title={`Số tiền khớp với hóa đơn ${selectedInvoice.code}`}>
            Có thể gán ngay, không cần ghi chú.
          </Alert>
        )}

        <Field
          label={`Ghi chú ${isMismatch ? '(bắt buộc khi lệch tiền)' : '(không bắt buộc)'}`}
          htmlFor='assign-invoice-note'
          hint={`${note.length}/${NOTE_MAX_LENGTH}`}
        >
          <Textarea
            id='assign-invoice-note'
            rows={3}
            maxLength={NOTE_MAX_LENGTH}
            value={note}
            onChange={(event) => setNote(event.target.value)}
            placeholder='Ví dụ: khách chuyển thừa 50.000đ, đã xác nhận qua điện thoại...'
          />
        </Field>
      </div>
    </Dialog>
  )
}

export default AssignInvoiceModal
