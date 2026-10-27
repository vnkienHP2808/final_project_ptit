import { useEffect, useMemo, useState } from 'react'
import { Alert, Button, Checkbox, Empty, Flex, Input, Modal, Table, Tag, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import dayjs from 'dayjs'
import { SearchOutlined, SwapOutlined } from '@ant-design/icons'
import invoiceService from '@/shared/services/invoice.service'
import type { AssignInvoicePayload, BankTransactionSummary } from '@/shared/types/bank-transaction.type'
import type { InvoiceSummary } from '@/shared/types/invoice.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatCurrency } from '@/shared/utils/number.util'
import { INVOICE_STATUS_LABELS } from '../../bank-transaction.util'

interface AssignInvoiceModalProps {
  transaction: BankTransactionSummary | null
  isSubmitting: boolean
  onCancel: () => void
  onSubmit: (payload: AssignInvoicePayload) => Promise<boolean>
}

const formatInvoiceTime = (value: string) => dayjs(value).format('DD/MM/YYYY HH:mm')

const columns: ColumnsType<InvoiceSummary> = [
  {
    title: 'Mã hóa đơn',
    dataIndex: 'code',
    key: 'code',
    width: 145,
    render: (value: string) => <Typography.Text strong>{value}</Typography.Text>
  },
  {
    title: 'Khách hàng',
    key: 'customer',
    width: 180,
    render: (_, invoice) => (
      <div className='min-w-0'>
        <div className='truncate text-sm font-medium text-slate-700'>{invoice.customerName || 'Khách lẻ'}</div>
        <div className='text-xs text-slate-400'>{invoice.customerPhone || 'Chưa có SĐT'}</div>
      </div>
    )
  },
  {
    title: 'Thời gian',
    dataIndex: 'createdAt',
    key: 'createdAt',
    width: 140,
    render: (value: string) => <span className='text-sm text-slate-600'>{formatInvoiceTime(value)}</span>
  },
  {
    title: 'Tổng tiền',
    dataIndex: 'totalAmount',
    key: 'totalAmount',
    width: 130,
    align: 'right',
    render: (value: number) => <span className='font-semibold text-slate-800'>{formatCurrency(Number(value))}</span>
  },
  {
    title: 'Trạng thái',
    key: 'status',
    width: 135,
    render: (_, invoice) => (
      <Tag color={INVOICE_STATUS_LABELS[invoice.status].color}>{INVOICE_STATUS_LABELS[invoice.status].label}</Tag>
    )
  }
]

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

  const difference =
    selectedInvoice && transaction ? Number(transaction.amount) - Number(selectedInvoice.totalAmount) : null
  const isAmountMismatch = difference !== null && Math.abs(difference) > 0.005
  const canSubmit =
    Boolean(selectedInvoice) && !isSubmitting && (!isAmountMismatch || (acceptAmountMismatch && note.trim().length > 0))

  const handleSubmit = async () => {
    if (!selectedInvoice || !canSubmit) return

    await onSubmit({
      invoiceId: selectedInvoice.id,
      acceptAmountMismatch: isAmountMismatch ? acceptAmountMismatch : false,
      note: note.trim() || undefined
    })
  }

  return (
    <Modal
      open={Boolean(transaction)}
      onCancel={() => {
        if (!isSubmitting) onCancel()
      }}
      width={860}
      maskClosable={!isSubmitting}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-sky-50 text-sky-600'>
            <SwapOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>Gán giao dịch với hóa đơn</div>
            <div className='text-xs font-normal text-slate-500'>
              Giao dịch {transaction?.referenceCode || (transaction ? `#${transaction.id}` : '')} ·{' '}
              {transaction ? formatCurrency(Number(transaction.amount)) : ''}
            </div>
          </div>
        </Flex>
      }
      footer={
        <Flex justify='flex-end' gap={8}>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button type='primary' onClick={handleSubmit} loading={isSubmitting} disabled={!canSubmit}>
            Gán hóa đơn
          </Button>
        </Flex>
      }
    >
      <div className='mt-4 flex flex-col gap-4'>
        <Alert
          type='info'
          showIcon
          message='Chỉ hiển thị hóa đơn chuyển khoản chưa hủy (tối đa 100 hóa đơn gần nhất).'
          description='Hóa đơn đang chờ thanh toán sẽ được xác nhận tự động khi gán giao dịch phù hợp.'
        />

        <Input
          allowClear
          value={keyword}
          onChange={(event) => setKeyword(event.target.value)}
          prefix={<SearchOutlined className='text-slate-400' />}
          placeholder='Tìm theo mã hóa đơn, tên khách hàng hoặc số điện thoại'
        />

        {loadError ? (
          <Alert
            type='error'
            showIcon
            message='Không tải được danh sách hóa đơn'
            description={loadError}
            action={
              <Button size='small' onClick={() => setReloadKey((key) => key + 1)}>
                Thử lại
              </Button>
            }
          />
        ) : (
          <Table<InvoiceSummary>
            rowKey='id'
            size='small'
            columns={columns}
            dataSource={filteredInvoices}
            loading={isLoading}
            scroll={{ x: 760, y: 300 }}
            pagination={{ pageSize: 6, showSizeChanger: false, size: 'small' }}
            rowSelection={{
              type: 'radio',
              selectedRowKeys: selectedInvoice ? [selectedInvoice.id] : [],
              onChange: (keys) => {
                const id = Number(keys[0])
                setSelectedInvoice(invoices.find((invoice) => invoice.id === id) ?? null)
              }
            }}
            onRow={(invoice) => ({
              className: 'cursor-pointer',
              onClick: () => setSelectedInvoice(invoice)
            })}
            locale={{
              emptyText: (
                <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description='Không có hóa đơn chuyển khoản phù hợp' />
              )
            }}
          />
        )}

        {selectedInvoice && isAmountMismatch && difference !== null && (
          <Alert
            type='warning'
            showIcon
            message={`Số tiền lệch ${formatCurrency(Math.abs(difference))} so với hóa đơn ${selectedInvoice.code}`}
            description={
              <div className='flex flex-col gap-2'>
                <span>
                  Giao dịch: <strong>{formatCurrency(Number(transaction?.amount ?? 0))}</strong> · Hóa đơn:{' '}
                  <strong>{formatCurrency(Number(selectedInvoice.totalAmount))}</strong>
                </span>
                <Checkbox
                  checked={acceptAmountMismatch}
                  onChange={(event) => setAcceptAmountMismatch(event.target.checked)}
                >
                  Tôi chấp nhận gán dù số tiền lệch và sẽ ghi rõ lý do
                </Checkbox>
              </div>
            }
          />
        )}

        {selectedInvoice && !isAmountMismatch && (
          <Alert
            type='success'
            showIcon
            message={`Số tiền khớp với hóa đơn ${selectedInvoice.code}`}
            description='Có thể gán ngay, không cần ghi chú.'
          />
        )}

        <div>
          <Typography.Text className='mb-1.5 block text-xs font-medium text-slate-500'>
            Ghi chú {isAmountMismatch ? '(bắt buộc khi lệch tiền)' : '(không bắt buộc)'}
          </Typography.Text>
          <Input.TextArea
            rows={3}
            maxLength={500}
            showCount
            value={note}
            onChange={(event) => setNote(event.target.value)}
            placeholder='Ví dụ: khách chuyển thừa 50.000đ, đã xác nhận qua điện thoại...'
          />
        </div>
      </div>
    </Modal>
  )
}

export default AssignInvoiceModal
