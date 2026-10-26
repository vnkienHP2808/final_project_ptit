import { useEffect, useState } from 'react'
import { Alert, Button, Descriptions, Empty, Flex, Modal, Spin, Table, Tag, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { ReloadOutlined, WalletOutlined } from '@ant-design/icons'
import supplierService from '@/shared/services/supplier.service'
import type { SupplierDebtDetail, SupplierDebtItem, SupplierRef } from '@/shared/types/supplier.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatCurrency } from '@/shared/utils/number.util'
import { formatSupplierDate } from '../../supplier.util'

interface SupplierDebtDetailModalProps {
  open: boolean
  supplier: SupplierRef | null
  onCancel: () => void
  onPayOrder: (supplier: SupplierRef) => void
  onPayOpening: (supplier: SupplierRef) => void
}

const SupplierDebtDetailModal = ({
  open,
  supplier,
  onCancel,
  onPayOrder,
  onPayOpening
}: SupplierDebtDetailModalProps) => {
  const [detail, setDetail] = useState<SupplierDebtDetail | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    if (!open) return
    setDetail(null)
    setLoadError(null)
  }, [open, supplier?.id])

  useEffect(() => {
    if (!open || !supplier) return
    let isCancelled = false

    const fetchDetail = async () => {
      setIsLoading(true)
      setLoadError(null)
      try {
        const response = await supplierService.getDebtDetail(supplier.id)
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
  }, [open, supplier, reloadKey])

  const orderDebt = detail?.items.reduce((sum, item) => sum + Number(item.remainingAmount), 0) ?? 0
  const hasOrderDebt = orderDebt > 0
  const hasOpeningDebt = Number(detail?.openingBalance ?? 0) > 0

  const columns: ColumnsType<SupplierDebtItem> = [
    {
      title: 'Mã phiếu nhập',
      dataIndex: 'code',
      key: 'code',
      width: 170,
      render: (code: string) => (
        <Typography.Text strong className='text-slate-800'>
          {code}
        </Typography.Text>
      )
    },
    {
      title: 'Ngày nhập',
      dataIndex: 'date',
      key: 'date',
      width: 120,
      render: (date: string) => formatSupplierDate(date)
    },
    {
      title: 'Hạn trả',
      dataIndex: 'dueDate',
      key: 'dueDate',
      width: 120,
      render: (dueDate: string | null) => {
        if (!dueDate) return <span className='text-slate-400'>—</span>
        const isOverdue = new Date(dueDate) < new Date(new Date().toDateString())
        return <Tag color={isOverdue ? 'error' : 'default'}>{formatSupplierDate(dueDate)}</Tag>
      }
    },
    {
      title: 'Tổng tiền',
      dataIndex: 'totalAmount',
      key: 'totalAmount',
      width: 140,
      align: 'right',
      render: (amount: number) => formatCurrency(Number(amount))
    },
    {
      title: 'Đã trả',
      dataIndex: 'paidAmount',
      key: 'paidAmount',
      width: 140,
      align: 'right',
      render: (amount: number) => formatCurrency(Number(amount))
    },
    {
      title: 'Còn nợ',
      dataIndex: 'remainingAmount',
      key: 'remainingAmount',
      width: 140,
      align: 'right',
      render: (amount: number) => (
        <span className={Number(amount) > 0 ? 'font-semibold text-rose-600' : 'text-slate-500'}>
          {formatCurrency(Number(amount))}
        </span>
      )
    }
  ]

  return (
    <Modal
      open={open}
      onCancel={onCancel}
      width={940}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-rose-50 text-rose-500'>
            <WalletOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>Chi tiết công nợ</div>
            <div className='text-xs font-normal text-slate-500'>
              {supplier ? `${supplier.name} · ${supplier.code}` : 'Nợ đầu kỳ và các phiếu nhập còn nợ'}
            </div>
          </div>
        </Flex>
      }
      footer={
        <Flex justify='space-between' gap={8} wrap>
          <Button icon={<ReloadOutlined />} onClick={() => setReloadKey((key) => key + 1)} loading={isLoading}>
            Làm mới
          </Button>
          <Flex gap={8}>
            <Button onClick={onCancel}>Đóng</Button>
            <Button disabled={!hasOpeningDebt} onClick={() => supplier && onPayOpening(supplier)}>
              Trả nợ đầu kỳ
            </Button>
            <Button type='primary' disabled={!hasOrderDebt} onClick={() => supplier && onPayOrder(supplier)}>
              Trả tiền phiếu nhập
            </Button>
          </Flex>
        </Flex>
      }
    >
      <div className='mt-4 flex flex-col gap-4'>
        {isLoading && !detail ? (
          <Flex justify='center' className='py-10'>
            <Spin />
          </Flex>
        ) : loadError ? (
          <Alert
            type='error'
            showIcon
            message='Không tải được chi tiết công nợ'
            description={loadError}
            action={
              <Button size='small' onClick={() => setReloadKey((key) => key + 1)}>
                Thử lại
              </Button>
            }
          />
        ) : detail ? (
          <>
            <Descriptions
              size='small'
              column={2}
              bordered
              items={[
                {
                  key: 'openingBalance',
                  label: 'Nợ đầu kỳ',
                  children: (
                    <span className='font-medium text-slate-800'>{formatCurrency(Number(detail.openingBalance))}</span>
                  )
                },
                {
                  key: 'orderDebt',
                  label: 'Nợ phiếu nhập',
                  children: <span className='font-medium text-slate-800'>{formatCurrency(orderDebt)}</span>
                },
                {
                  key: 'totalDebt',
                  label: 'Tổng nợ',
                  children: (
                    <span className='font-semibold text-rose-600'>{formatCurrency(Number(detail.totalDebt))}</span>
                  )
                },
                {
                  key: 'items',
                  label: 'Số phiếu còn nợ',
                  children: detail.items.filter((item) => Number(item.remainingAmount) > 0).length
                }
              ]}
            />

            {!hasOrderDebt && (
              <Alert
                type='info'
                showIcon
                message='Không còn nợ phiếu nhập'
                description='Các phiếu nhập của nhà cung cấp đã được thanh toán đủ hoặc chưa có phiếu nào còn nợ.'
              />
            )}

            <Table<SupplierDebtItem>
              rowKey='id'
              columns={columns}
              dataSource={detail.items}
              scroll={{ x: 800 }}
              locale={{
                emptyText: (
                  <Empty
                    image={Empty.PRESENTED_IMAGE_SIMPLE}
                    description={<span className='text-slate-500'>Không có phiếu nhập nào còn nợ</span>}
                  />
                )
              }}
              pagination={false}
            />
          </>
        ) : null}
      </div>
    </Modal>
  )
}

export default SupplierDebtDetailModal
