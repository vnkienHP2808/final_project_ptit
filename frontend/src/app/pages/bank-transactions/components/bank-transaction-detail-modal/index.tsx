import { useState } from 'react'
import {
  Alert,
  Button,
  DateText,
  DescriptionList,
  Dialog,
  Money,
  StatusBadge,
  Tag,
  formatMoney
} from '@/shared/design-system'
import type { BankTransactionDetail, BankTransactionSummary } from '@/shared/types/bank-transaction.type'
import { isAmountMismatch, isResolvableStatus, transactionLabel } from '../../bank-transaction.util'

interface BankTransactionDetailModalProps {
  detail: BankTransactionDetail | null
  onClose: () => void
  onAssign: (transaction: BankTransactionSummary) => void
  onRefund: (transaction: BankTransactionSummary) => void
}

const BankTransactionDetailModal = ({ detail, onClose, onAssign, onRefund }: BankTransactionDetailModalProps) => {
  const transaction = detail?.bankTransactionSummary ?? null
  const isResolvable = transaction ? isResolvableStatus(transaction.status) : false
  const isNeedsRefund = transaction?.status === 'NEEDS_REFUND'
  const difference =
    detail && detail.invoiceTotalAmount !== null
      ? Number(detail.bankTransactionSummary.amount) - Number(detail.invoiceTotalAmount)
      : null
  const isMismatch = isAmountMismatch(difference)
  const [confirmReassign, setConfirmReassign] = useState(false)

  // Đổi sang giao dịch khác thì bỏ bước xác nhận gán lại đang dở
  const [shownDetail, setShownDetail] = useState(detail)
  if (shownDetail !== detail) {
    setShownDetail(detail)
    setConfirmReassign(false)
  }

  const renderActions = () => {
    if (!transaction || !isResolvable) return null

    // Nếu giao dịch đã gán hóa đơn rồi và đang ở bước xác nhận gán lại
    if (detail?.invoiceCode && confirmReassign) {
      return (
        <>
          <Button onClick={() => setConfirmReassign(false)}>Hủy</Button>
          <Button
            variant='primary'
            icon='swap'
            onClick={() => {
              setConfirmReassign(false)
              onAssign(transaction)
            }}
          >
            Xác nhận gán lại hóa đơn
          </Button>
        </>
      )
    }

    const assignButton = (
      <Button
        variant={isNeedsRefund ? 'secondary' : 'primary'}
        icon='swap'
        onClick={() => {
          if (detail?.invoiceCode) {
            setConfirmReassign(true)
            return
          }
          onAssign(transaction)
        }}
      >
        Gán hóa đơn
      </Button>
    )
    const refundButton = (
      <Button variant={isNeedsRefund ? 'danger' : 'secondary'} icon='rollback' onClick={() => onRefund(transaction)}>
        Đánh dấu đã hoàn tiền
      </Button>
    )

    // Nút chính đặt cuối: cần hoàn tiền thì hoàn tiền là việc chính, còn lại là gán hóa đơn
    return isNeedsRefund ? (
      <>
        {assignButton}
        {refundButton}
      </>
    ) : (
      <>
        {refundButton}
        {assignButton}
      </>
    )
  }

  return (
    <Dialog
      open={Boolean(detail)}
      onClose={onClose}
      size='lg'
      icon='bank'
      title='Chi tiết giao dịch ngân hàng'
      description={
        transaction ? (
          transaction.referenceCode ? (
            <span className='sb-mono'>{transaction.referenceCode}</span>
          ) : (
            `Giao dịch #${transaction.id}`
          )
        ) : (
          'Thông tin giao dịch'
        )
      }
      footer={
        <>
          <Button onClick={onClose}>Đóng</Button>
          {renderActions()}
        </>
      }
    >
      {detail && transaction && (
        <div className='flex flex-col gap-4'>
          {transaction.status === 'NEEDS_REFUND' && (
            <Alert tone='danger' title='Giao dịch cần hoàn tiền'>
              Tiền đã về nhưng hóa đơn không hợp lệ hoặc đã được xử lý. Kiểm tra lại với khách rồi đánh dấu đã hoàn
              tiền.
            </Alert>
          )}
          {transaction.status === 'MATCHED' && (
            <Alert tone='success' title='Giao dịch đã được đối soát và khớp với hóa đơn.' />
          )}
          {transaction.status === 'REFUNDED' && (
            <Alert tone='info' title='Giao dịch đã được đánh dấu hoàn tiền cho khách.' />
          )}

          {detail.invoiceCode && confirmReassign && (
            <Alert tone='warning' title='Giao dịch này đã được gán hóa đơn'>
              {`Bạn đang gán lại hóa đơn khác cho giao dịch ${transactionLabel(transaction)}. Hóa đơn ${detail.invoiceCode} sẽ bị thay đổi trạng thái đối soát.`}
            </Alert>
          )}

          <DescriptionList
            layout='stacked'
            items={[
              {
                label: 'Mã tham chiếu',
                value: (
                  <span className='sb-mono text-text-strong font-semibold'>{transaction.referenceCode || '—'}</span>
                )
              },
              { label: 'Tài khoản nhận', value: transaction.accountNumber || '—' },
              { label: 'Số tiền', value: <Money value={Number(transaction.amount)} tone='auto' strong /> },
              { label: 'Thời gian giao dịch', value: <DateText value={transaction.bankTime} mode='datetime' /> },
              { label: 'Mã thanh toán', value: <span className='sb-mono'>{transaction.paymentCode || '—'}</span> },
              { label: 'Trạng thái', value: <StatusBadge kind='bank' status={transaction.status} /> }
            ]}
          />

          <DescriptionList
            layout='stacked'
            items={[
              {
                label: 'Nội dung chuyển khoản',
                value: (
                  <span className='[overflow-wrap:anywhere] break-words whitespace-pre-wrap'>
                    {transaction.content || '—'}
                  </span>
                )
              },
              ...(transaction.note
                ? [
                    {
                      label: 'Ghi chú xử lý',
                      value: (
                        <span className='text-text-secondary [overflow-wrap:anywhere] break-words whitespace-pre-wrap'>
                          {transaction.note}
                        </span>
                      )
                    }
                  ]
                : [])
            ]}
          />

          <section className='rounded-card border-border-subtle bg-surface-subtle border p-4'>
            <h3 className='text-text-strong mb-3 text-sm font-semibold'>Hóa đơn đã gán</h3>

            {detail.invoiceCode ? (
              <div className='flex flex-col gap-3'>
                <DescriptionList
                  layout='stacked'
                  items={[
                    {
                      label: 'Mã hóa đơn',
                      value: <span className='sb-mono text-text-strong font-semibold'>{detail.invoiceCode}</span>
                    },
                    {
                      label: 'Trạng thái hóa đơn',
                      value: detail.invoiceStatus ? <StatusBadge kind='invoice' status={detail.invoiceStatus} /> : '—'
                    },
                    {
                      label: 'Tổng tiền hóa đơn',
                      value:
                        detail.invoiceTotalAmount !== null ? <Money value={Number(detail.invoiceTotalAmount)} /> : '—'
                    },
                    {
                      label: 'Chênh lệch',
                      value:
                        difference === null ? (
                          '—'
                        ) : isMismatch ? (
                          <Tag tone={difference > 0 ? 'attention' : 'danger'}>
                            {difference > 0 ? 'Thừa' : 'Thiếu'} {formatMoney(Math.abs(difference))}
                          </Tag>
                        ) : (
                          <Tag tone='success'>Khớp số tiền</Tag>
                        )
                    }
                  ]}
                />
                {isMismatch && transaction.status !== 'MATCHED' && transaction.status !== 'REFUNDED' && (
                  <Alert tone='warning' title='Số tiền giao dịch lệch tổng tiền hóa đơn'>
                    Nếu vẫn muốn gán hóa đơn, cần tích chấp nhận lệch tiền và ghi chú lý do.
                  </Alert>
                )}
              </div>
            ) : (
              <p className='text-text-muted text-sm'>
                Giao dịch chưa được gán hóa đơn. Chọn “Gán hóa đơn” để đối soát với hóa đơn chuyển khoản.
              </p>
            )}
          </section>
        </div>
      )}
    </Dialog>
  )
}

export default BankTransactionDetailModal
