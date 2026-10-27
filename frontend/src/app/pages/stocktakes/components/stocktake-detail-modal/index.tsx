import { useEffect, useState } from 'react'
import {
  Alert,
  Button,
  Descriptions,
  Empty,
  Flex,
  InputNumber,
  Modal,
  Select,
  Spin,
  Table,
  Tag,
  Typography
} from 'antd'
import type { ColumnsType } from 'antd/es/table'
import {
  AuditOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  DeleteOutlined,
  SaveOutlined,
  SendOutlined
} from '@ant-design/icons'
import categoryService from '@/shared/services/category.service'
import stocktakeService from '@/shared/services/stocktake.service'
import type { Category } from '@/shared/types/category.type'
import type { StocktakeDetail, StocktakeItem, StocktakeSummary } from '@/shared/types/stocktake.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import {
  formatStocktakeDate,
  formatStocktakeQuantity,
  getDifferenceTone,
  isEditableStatus,
  STOCKTAKE_STATUS_META
} from '../../stocktake.util'

interface StocktakeDetailModalProps {
  stocktakeId: number | null
  version: number
  onClose: () => void
  onSubmit: (id: number) => void
  onApprove: (id: number) => void
  onReject: (stocktake: StocktakeSummary) => void
  onDelete: (stocktake: StocktakeSummary) => void
  onSaved: () => void
}

const StocktakeDetailModal = ({
  stocktakeId,
  version,
  onClose,
  onSubmit,
  onApprove,
  onReject,
  onDelete,
  onSaved
}: StocktakeDetailModalProps) => {
  const { showSuccess, showError } = useNotificationHook()
  const [detail, setDetail] = useState<StocktakeDetail | null>(null)
  const [entries, setEntries] = useState<Record<number, number | null>>({})
  const [categories, setCategories] = useState<Category[]>([])
  const [categoryId, setCategoryId] = useState<number | undefined>(undefined)
  const [isLoading, setIsLoading] = useState(false)
  const [isSaving, setIsSaving] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    categoryService
      .getOptions()
      .then((response) => setCategories(response.data.data.content))
      .catch(() => setCategories([]))
  }, [])

  // Mỗi phiếu mở lại bắt đầu từ bộ lọc nhóm mặc định
  useEffect(() => {
    setCategoryId(undefined)
  }, [stocktakeId])

  useEffect(() => {
    if (!stocktakeId) {
      setDetail(null)
      setEntries({})
      setLoadError(null)
      return
    }

    let isCancelled = false
    setIsLoading(true)
    setLoadError(null)

    const fetchDetail = async () => {
      try {
        const response = await stocktakeService.getDetail(stocktakeId)
        if (isCancelled) return

        const next = response.data.data
        setDetail(next)
        setEntries(Object.fromEntries(next.items.map((item) => [item.variantId, item.actualQuantity])))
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
  }, [stocktakeId, version, reloadKey])

  const summary = detail?.stocktakeResponse
  const isEditable = summary ? isEditableStatus(summary.status) : false

  const hasChanges =
    detail?.items.some((item) => (entries[item.variantId] ?? null) !== (item.actualQuantity ?? null)) ?? false
  const enteredCount =
    detail?.items.filter((item) => entries[item.variantId] !== null && entries[item.variantId] !== undefined).length ??
    0
  const visibleItems = detail
    ? categoryId
      ? detail.items.filter((item) => item.categoryId === categoryId)
      : detail.items
    : []

  const updateEntry = (variantId: number, value: number | null) => {
    setEntries((current) => ({ ...current, [variantId]: value }))
  }

  const handleSave = async () => {
    if (!stocktakeId || !detail) return

    const itemsToSave = detail.items.map((item) => ({
      variantId: item.variantId,
      actualQuantity: entries[item.variantId] ?? null
    }))

    if (!itemsToSave.some((item) => item.actualQuantity !== null)) {
      showError('Vui lòng nhập số đếm thực tế cho ít nhất một biến thể')
      return
    }

    setIsSaving(true)
    try {
      const response = await stocktakeService.updateItems(stocktakeId, itemsToSave)
      showSuccess(response.data.message)
      const next = response.data.data
      setDetail(next)
      setEntries(Object.fromEntries(next.items.map((item) => [item.variantId, item.actualQuantity])))
      onSaved()
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setIsSaving(false)
    }
  }

  const columns: ColumnsType<StocktakeItem> = [
    {
      title: 'SKU',
      dataIndex: 'sku',
      key: 'sku',
      width: 140,
      render: (value: string) => <Typography.Text strong>{value}</Typography.Text>
    },
    {
      title: 'Biến thể',
      key: 'variantName',
      render: (_, item) => (
        <div className='min-w-0'>
          <div className='font-medium text-slate-800'>{item.variantName}</div>
          <div className='text-xs text-slate-500'>
            {item.categoryName || 'Chưa phân nhóm'} · {item.unit}
          </div>
        </div>
      )
    },
    {
      title: 'Tồn hệ thống',
      dataIndex: 'systemQuantity',
      key: 'systemQuantity',
      width: 140,
      align: 'right',
      render: (value: number) => (
        <span className='font-medium text-slate-700'>{formatStocktakeQuantity(Number(value))}</span>
      )
    },
    {
      title: 'Số đếm thực tế',
      key: 'actualQuantity',
      width: 170,
      render: (_, item) => (
        <InputNumber
          min={0}
          precision={3}
          value={entries[item.variantId] ?? undefined}
          onChange={(value) => updateEntry(item.variantId, value)}
          disabled={!isEditable || isSaving}
          placeholder='Chưa nhập'
          className='w-full'
          aria-label={`Số đếm thực tế ${item.variantName}`}
        />
      )
    },
    {
      title: 'Chênh lệch',
      key: 'difference',
      width: 130,
      align: 'right',
      render: (_, item) => {
        const actual = entries[item.variantId]
        const difference = actual === null || actual === undefined ? null : Number(actual) - Number(item.systemQuantity)
        const prefix = difference !== null && difference > 0 ? '+' : ''

        return (
          <span className={`font-semibold ${getDifferenceTone(difference)}`}>
            {difference === null ? '—' : `${prefix}${formatStocktakeQuantity(difference)}`}
          </span>
        )
      }
    }
  ]

  const canSubmit = isEditable && !hasChanges && enteredCount > 0
  const submitHint = hasChanges
    ? 'Hãy lưu số đếm trước khi gửi duyệt'
    : enteredCount === 0
      ? 'Cần nhập ít nhất một số đếm thực tế'
      : ''

  return (
    <Modal
      open={Boolean(stocktakeId)}
      onCancel={onClose}
      width={1050}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-emerald-50 text-emerald-600'>
            <AuditOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>Chi tiết phiếu kiểm kê</div>
            <div className='text-xs font-normal text-slate-500'>{summary?.code ?? 'Đang tải phiếu kiểm kê'}</div>
          </div>
        </Flex>
      }
      footer={
        <Flex justify='space-between' gap={8} wrap>
          <Flex gap={8} wrap>
            <Button onClick={onClose}>Đóng</Button>
            {summary?.status === 'DRAFT' && (
              <Button danger icon={<DeleteOutlined />} onClick={() => onDelete(summary)}>
                Xóa phiếu nháp
              </Button>
            )}
          </Flex>
          {summary && (
            <Flex gap={8} wrap>
              {isEditable && (
                <>
                  <Button
                    icon={<SaveOutlined />}
                    loading={isSaving}
                    disabled={!hasChanges}
                    onClick={() => void handleSave()}
                  >
                    Lưu số đếm
                  </Button>
                  <Button
                    type='primary'
                    icon={<SendOutlined />}
                    disabled={!canSubmit}
                    title={submitHint || undefined}
                    onClick={() => onSubmit(summary.id)}
                  >
                    Gửi duyệt
                  </Button>
                </>
              )}
              {summary.status === 'PENDING_APPROVAL' && (
                <>
                  <Button danger icon={<CloseCircleOutlined />} onClick={() => onReject(summary)}>
                    Từ chối
                  </Button>
                  <Button type='primary' icon={<CheckCircleOutlined />} onClick={() => onApprove(summary.id)}>
                    Duyệt và điều chỉnh tồn
                  </Button>
                </>
              )}
            </Flex>
          )}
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
            message='Không tải được chi tiết phiếu kiểm kê'
            description={loadError}
            action={
              <Button size='small' onClick={() => setReloadKey((key) => key + 1)}>
                Thử lại
              </Button>
            }
          />
        ) : detail && summary ? (
          <>
            <Descriptions bordered size='small' column={{ xs: 1, sm: 2 }}>
              <Descriptions.Item label='Mã phiếu'>
                <Typography.Text strong>{summary.code}</Typography.Text>
              </Descriptions.Item>
              <Descriptions.Item label='Trạng thái'>
                <Tag color={STOCKTAKE_STATUS_META[summary.status].color}>
                  {STOCKTAKE_STATUS_META[summary.status].label}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label='Kho'>{summary.warehouseName}</Descriptions.Item>
              <Descriptions.Item label='Ngày kiểm kê'>{formatStocktakeDate(summary.stocktakeDate)}</Descriptions.Item>
              <Descriptions.Item label='Người lập'>{summary.createdByName || '—'}</Descriptions.Item>
              <Descriptions.Item label='Người duyệt'>{summary.approvedByName || '—'}</Descriptions.Item>
              <Descriptions.Item label='Ghi chú' span={2}>
                {summary.note || 'Không có ghi chú'}
              </Descriptions.Item>
            </Descriptions>

            {summary.status === 'REJECTED' && summary.rejectReason && (
              <Alert type='error' showIcon message='Phiếu đã bị từ chối' description={summary.rejectReason} />
            )}

            {isEditable && (
              <Alert
                type={hasChanges ? 'warning' : 'info'}
                showIcon
                message={hasChanges ? 'Có số đếm chưa được lưu' : 'Nhập số đếm thực tế cho từng biến thể'}
                description={
                  hasChanges
                    ? 'Bấm "Lưu số đếm" trước khi gửi duyệt để tránh mất dữ liệu vừa nhập.'
                    : 'Dòng để trống được xem là chưa kiểm kê và sẽ không điều chỉnh tồn kho khi duyệt.'
                }
              />
            )}

            <Flex align='center' justify='space-between' gap={8} wrap>
              <Flex align='center' gap={8}>
                <Typography.Text strong>Danh sách biến thể</Typography.Text>
                <Tag className='!mr-0' color='green'>
                  {enteredCount}/{detail.items.length} đã nhập
                </Tag>
              </Flex>
              <Select<number>
                allowClear
                value={categoryId}
                onChange={setCategoryId}
                placeholder='Tất cả nhóm sản phẩm'
                className='w-full sm:w-64'
                options={categories.map((category) => ({ value: category.id, label: category.name }))}
              />
            </Flex>

            <Table<StocktakeItem>
              rowKey='id'
              columns={columns}
              dataSource={visibleItems}
              pagination={false}
              size='small'
              scroll={{ x: 820, y: 380 }}
              locale={{
                emptyText: (
                  <Empty
                    image={Empty.PRESENTED_IMAGE_SIMPLE}
                    description={
                      categoryId
                        ? 'Không có biến thể nào thuộc nhóm sản phẩm đã chọn'
                        : 'Kho chưa có biến thể sản phẩm nào để kiểm kê'
                    }
                  />
                )
              }}
            />
          </>
        ) : null}
      </div>
    </Modal>
  )
}

export default StocktakeDetailModal
