import { useState } from 'react'
import { Alert, Button, Descriptions, Flex, Modal, Tag, Typography } from 'antd'
import { BankOutlined, RollbackOutlined, SwapOutlined } from '@ant-design/icons'
import type { BankTransactionDetail, BankTransactionSummary } from '@/shared/types/bank-transaction.type'
import { formatCurrency } from '@/shared/utils/number.util'
import {
  BANK_TRANSACTION_STATUS_META,
  INVOICE_STATUS_LABELS,
  formatBankTransactionTime,
  isResolvableStatus
} from '../../bank-transaction.util'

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
  const isMismatch = difference !== null && Math.abs(difference) > 0.005
  const [confirmReassign, setConfirmReassign] = useState(false)

  const renderActions = () => {
    if (!transaction || !isResolvable) return null

    // Nếu giao dịch đã gán hóa đơn rồi và đang ở bước xác nhận gán lại
    if (detail?.invoiceCode && confirmReassign) {
      return (
        <Flex gap={8} wrap>
          <Button
            icon={<SwapOutlined />}
            onClick={() => {
              setConfirmReassign(false)
              onAssign(transaction)
            }}
            type='primary'
          >
            Xác nhận gán lại hóa đơn
          </Button>
          <Button onClick={() => setConfirmReassign(false)}>Hủy</Button>
        </Flex>
      )
    }

    const assignButton = (
      <Button
        icon={<SwapOutlined />}
        onClick={() => {
          if (detail?.invoiceCode) {
            setConfirmReassign(true)
            return
          }
          onAssign(transaction)
        }}
        type={isNeedsRefund ? 'default' : 'primary'}
      >
        Gán hóa đơn
      </Button>
    )
    const refundButton = (
      <Button
        icon={<RollbackOutlined />}
        onClick={() => onRefund(transaction)}
        type={isNeedsRefund ? 'primary' : 'default'}
        danger={isNeedsRefund}
      >
        Đánh dấu đã hoàn tiền
      </Button>
    )

    return isNeedsRefund ? (
      <Flex gap={8} wrap>
        {assignButton}
        {refundButton}
      </Flex>
    ) : (
      <Flex gap={8} wrap>
        {refundButton}
        {assignButton}
      </Flex>
    )
  }

  return (
    <Modal
      open={Boolean(detail)}
      onCancel={onClose}
      width={820}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-emerald-50 text-emerald-600'>
            <BankOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>Chi tiết giao dịch ngân hàng</div>
            <div className='text-xs font-normal text-slate-500'>
              {transaction?.referenceCode || (transaction ? `Giao dịch #${transaction.id}` : 'Thông tin giao dịch')}
            </div>
          </div>
        </Flex>
      }
      footer={
        <Flex justify={isResolvable ? 'space-between' : 'flex-end'} align='center' gap={8} wrap>
          <Button onClick={onClose}>Đóng</Button>
          {renderActions()}
        </Flex>
      }
    >
      {detail && transaction && (
        <div className='mt-4 flex flex-col gap-4'>
          {transaction.status === 'NEEDS_REFUND' && (
            <Alert
              type='error'
              showIcon
              message='Giao dịch cần hoàn tiền'
              description='Tiền đã về nhưng hóa đơn không hợp lệ hoặc đã được xử lý. Kiểm tra lại với khách rồi đánh dấu đã hoàn tiền.'
            />
          )}
          {transaction.status === 'MATCHED' && (
            <Alert type='success' showIcon message='Giao dịch đã được đối soát và khớp với hóa đơn.' />
          )}
          {transaction.status === 'REFUNDED' && (
            <Alert type='info' showIcon message='Giao dịch đã được đánh dấu hoàn tiền cho khách.' />
          )}

          {detail?.invoiceCode && confirmReassign && (
            <Alert
              type='warning'
              showIcon
              message='Giao dịch này đã được gán hóa đơn'
              description={`Bạn đang gán lại hóa đơn khác cho giao dịch ${transaction.referenceCode || `#${transaction.id}`}. Hóa đơn ${detail.invoiceCode} sẽ bị thay đổi trạng thái đối soát.`}
            />
          )}

          <Descriptions
            bordered
            size='small'
            column={2}
            labelStyle={{ width: 145, whiteSpace: 'normal' }}
            contentStyle={{ minWidth: 0, overflowWrap: 'anywhere' }}
          >
            <Descriptions.Item label='Mã tham chiếu'>
              <Typography.Text strong>{transaction.referenceCode || '—'}</Typography.Text>
            </Descriptions.Item>
            <Descriptions.Item label='Tài khoản nhận'>{transaction.accountNumber || '—'}</Descriptions.Item>
            <Descriptions.Item label='Số tiền'>
              <Typography.Text strong className='text-emerald-700'>
                {formatCurrency(Number(transaction.amount))}
              </Typography.Text>
            </Descriptions.Item>
            <Descriptions.Item label='Thời gian giao dịch'>
              {formatBankTransactionTime(transaction.bankTime)}
            </Descriptions.Item>
            <Descriptions.Item label='Mã thanh toán'>{transaction.paymentCode || '—'}</Descriptions.Item>
            <Descriptions.Item label='Trạng thái'>
              <Tag color={BANK_TRANSACTION_STATUS_META[transaction.status].color}>
                {BANK_TRANSACTION_STATUS_META[transaction.status].label}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label='Nội dung chuyển khoản' span={2}>
              <span className='break-words whitespace-pre-wrap'>{transaction.content || '—'}</span>
            </Descriptions.Item>
            {transaction.note && (
              <Descriptions.Item label='Ghi chú xử lý' span={2}>
                <span className='break-words whitespace-pre-wrap text-slate-600'>{transaction.note}</span>
              </Descriptions.Item>
            )}
          </Descriptions>

          <div className='rounded-xl border border-slate-200 bg-slate-50/70 p-4'>
            <Typography.Title level={5} className='!mb-3 !text-sm'>
              Hóa đơn đã gán
            </Typography.Title>

            {detail.invoiceCode ? (
              <div className='flex flex-col gap-3'>
                <Descriptions
                  size='small'
                  column={2}
                  labelStyle={{ width: 145, whiteSpace: 'normal' }}
                  contentStyle={{ minWidth: 0, overflowWrap: 'anywhere' }}
                >
                  <Descriptions.Item label='Mã hóa đơn'>
                    <Typography.Text strong>{detail.invoiceCode}</Typography.Text>
                  </Descriptions.Item>
                  <Descriptions.Item label='Trạng thái hóa đơn'>
                    {detail.invoiceStatus ? (
                      <Tag color={INVOICE_STATUS_LABELS[detail.invoiceStatus].color}>
                        {INVOICE_STATUS_LABELS[detail.invoiceStatus].label}
                      </Tag>
                    ) : (
                      '—'
                    )}
                  </Descriptions.Item>
                  <Descriptions.Item label='Tổng tiền hóa đơn'>
                    {detail.invoiceTotalAmount !== null ? formatCurrency(Number(detail.invoiceTotalAmount)) : '—'}
                  </Descriptions.Item>
                  <Descriptions.Item label='Chênh lệch'>
                    {difference === null ? (
                      '—'
                    ) : isMismatch ? (
                      <Tag color={difference > 0 ? 'orange' : 'volcano'} className='!mr-0'>
                        {difference > 0 ? 'Thừa' : 'Thiếu'} {formatCurrency(Math.abs(difference))}
                      </Tag>
                    ) : (
                      <Tag color='green' className='!mr-0'>
                        Khớp số tiền
                      </Tag>
                    )}
                  </Descriptions.Item>
                </Descriptions>
                {isMismatch &&
                  transaction.status !== 'MATCHED' &&
                  transaction.status !== 'REFUNDED' &&
                (
                  <Alert
                    type='warning'
                    showIcon
                    message='Số tiền giao dịch lệch tổng tiền hóa đơn'
                    description='Nếu vẫn muốn gán hóa đơn, cần tích chấp nhận lệch tiền và ghi chú lý do.'
                  />
                )}
              </div>
            ) : (
              <div className='text-sm text-slate-500'>
                Giao dịch chưa được gán hóa đơn. Chọn “Gán hóa đơn” để đối soát với hóa đơn chuyển khoản.
              </div>
            )}
          </div>
        </div>
      )}
    </Modal>
  )
}

export default BankTransactionDetailModal
