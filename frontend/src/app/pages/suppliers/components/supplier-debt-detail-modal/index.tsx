import { useEffect, useState } from 'react'
import {
  Alert,
  Button,
  DataTable,
  DateText,
  DescriptionList,
  Dialog,
  Money,
  StateView,
  Tag,
  type DataColumn
} from '@/shared/design-system'
import supplierService from '@/shared/services/supplier.service'
import type { SupplierDebtDetail, SupplierDebtItem, SupplierRef } from '@/shared/types/supplier.type'
import { getErrorMessage } from '@/shared/utils/error.util'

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

  const columns: DataColumn<SupplierDebtItem>[] = [
    {
      key: 'code',
      title: 'Mã phiếu nhập',
      width: 170,
      render: (item) => <span className='sb-mono text-text-strong font-medium'>{item.code}</span>
    },
    {
      key: 'date',
      title: 'Ngày nhập',
      width: 120,
      render: (item) => <DateText value={item.date} />
    },
    {
      key: 'dueDate',
      title: 'Hạn trả',
      width: 130,
      render: (item) => {
        if (!item.dueDate) return <span className='text-text-muted'>—</span>
        const isOverdue = new Date(item.dueDate) < new Date(new Date().toDateString())
        return (
          <Tag tone={isOverdue ? 'danger' : undefined}>
            <DateText value={item.dueDate} />
          </Tag>
        )
      }
    },
    {
      key: 'totalAmount',
      title: 'Tổng tiền',
      width: 140,
      align: 'num',
      render: (item) => <Money value={Number(item.totalAmount)} />
    },
    {
      key: 'paidAmount',
      title: 'Đã trả',
      width: 140,
      align: 'num',
      render: (item) => <Money value={Number(item.paidAmount)} />
    },
    {
      key: 'remainingAmount',
      title: 'Còn nợ',
      width: 140,
      align: 'num',
      render: (item) =>
        Number(item.remainingAmount) > 0 ? (
          <Money value={Number(item.remainingAmount)} tone='negative' strong />
        ) : (
          <Money value={Number(item.remainingAmount)} className='text-text-muted' />
        )
    }
  ]

  return (
    <Dialog
      open={open}
      size='xl'
      icon='wallet'
      title='Chi tiết công nợ'
      description={supplier ? `${supplier.name} · ${supplier.code}` : 'Nợ đầu kỳ và các phiếu nhập còn nợ'}
      onClose={onCancel}
      footer={
        <>
          {/* "Làm mới" nằm bên trái, các nút thao tác bên phải và nút chính đặt cuối */}
          <Button
            icon='reload'
            variant='ghost'
            className='mr-auto'
            loading={isLoading}
            onClick={() => setReloadKey((key) => key + 1)}
          >
            Làm mới
          </Button>
          <Button variant='secondary' onClick={onCancel}>
            Đóng
          </Button>
          <Button disabled={!hasOpeningDebt} onClick={() => supplier && onPayOpening(supplier)}>
            Trả nợ đầu kỳ
          </Button>
          <Button variant='primary' disabled={!hasOrderDebt} onClick={() => supplier && onPayOrder(supplier)}>
            Trả tiền phiếu nhập
          </Button>
        </>
      }
    >
      <div className='flex flex-col gap-4'>
        {isLoading && !detail ? (
          <StateView compact kind='loading' />
        ) : loadError ? (
          <Alert
            tone='danger'
            title='Không tải được chi tiết công nợ'
            actions={
              <Button size='sm' icon='reload' onClick={() => setReloadKey((key) => key + 1)}>
                Thử lại
              </Button>
            }
          >
            {loadError}
          </Alert>
        ) : detail ? (
          <>
            <DescriptionList
              layout='stacked'
              items={[
                { label: 'Nợ đầu kỳ', value: <Money value={Number(detail.openingBalance)} strong /> },
                { label: 'Nợ phiếu nhập', value: <Money value={orderDebt} strong /> },
                { label: 'Tổng nợ', value: <Money value={Number(detail.totalDebt)} tone='negative' strong /> },
                {
                  label: 'Số phiếu còn nợ',
                  value: (
                    <span className='sb-num'>
                      {detail.items.filter((item) => Number(item.remainingAmount) > 0).length}
                    </span>
                  )
                }
              ]}
            />

            {!hasOrderDebt && (
              <Alert tone='info' title='Không còn nợ phiếu nhập'>
                Các phiếu nhập của nhà cung cấp đã được thanh toán đủ hoặc chưa có phiếu nào còn nợ.
              </Alert>
            )}

            <div className='rounded-card border-border-subtle overflow-hidden border'>
              <DataTable<SupplierDebtItem>
                rowKey='id'
                columns={columns}
                rows={detail.items}
                stickyHeader={false}
                empty={<StateView compact kind='empty' title='Không có phiếu nhập nào còn nợ' />}
              />
            </div>
          </>
        ) : null}
      </div>
    </Dialog>
  )
}

export default SupplierDebtDetailModal
