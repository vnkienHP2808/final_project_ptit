import { useEffect, useState } from 'react'
import {
  Alert,
  Button,
  DataTable,
  DescriptionList,
  Dialog,
  Field,
  Icon,
  NumberInput,
  Select,
  StateView,
  StatusBadge,
  Tag,
  type DataColumn
} from '@/shared/design-system'
import categoryService from '@/shared/services/category.service'
import stocktakeService from '@/shared/services/stocktake.service'
import type { Category } from '@/shared/types/category.type'
import type { StocktakeDetail, StocktakeItem, StocktakeSummary } from '@/shared/types/stocktake.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import { formatStocktakeDate, formatStocktakeQuantity, getDifferenceTone, isEditableStatus } from '../../stocktake.util'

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

/** Số đếm thực tế giữ tối đa 3 chữ số thập phân như InputNumber precision={3} trước đây */
const COUNT_DECIMALS = 3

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
  // Câu lỗi của ô số đếm đang gõ sai, theo variantId: còn lỗi thì không cho lưu và gửi duyệt
  const [countErrors, setCountErrors] = useState<Record<number, string>>({})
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

  // Mỗi phiếu mở lại bắt đầu từ bộ lọc nhóm mặc định và không còn lỗi của phiếu trước
  useEffect(() => {
    setCategoryId(undefined)
    setCountErrors({})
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

  const countErrorItems = detail?.items.filter((item) => countErrors[item.variantId]) ?? []
  const hasCountError = countErrorItems.length > 0

  const updateEntry = (variantId: number, value: number | null) => {
    setEntries((current) => ({ ...current, [variantId]: value }))
  }

  const setCountError = (variantId: number, message: string | null) => {
    setCountErrors((current) => {
      if ((current[variantId] ?? null) === message) return current
      const next = { ...current }
      if (message === null) delete next[variantId]
      else next[variantId] = message
      return next
    })
  }

  const changeCategory = (value: string) => {
    const nextCategoryId = value ? Number(value) : undefined
    setCategoryId(nextCategoryId)
    // Dòng bị ẩn thì ô nhập bị gỡ, chữ gõ sai mất theo (số đếm của dòng đó đang là trống): bỏ lỗi của dòng ẩn
    if (nextCategoryId && detail) {
      const hiddenIds = detail.items.filter((item) => item.categoryId !== nextCategoryId).map((item) => item.variantId)
      setCountErrors((current) => {
        if (!hiddenIds.some((id) => current[id])) return current
        const next = { ...current }
        hiddenIds.forEach((id) => delete next[id])
        return next
      })
    }
  }

  const handleSave = async () => {
    if (!stocktakeId || !detail || hasCountError) return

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

  const columns: DataColumn<StocktakeItem>[] = [
    {
      key: 'sku',
      title: 'SKU',
      width: 140,
      render: (item) => <span className='sb-mono text-text-strong font-semibold'>{item.sku}</span>
    },
    {
      key: 'variantName',
      title: 'Biến thể',
      render: (item) => (
        <div className='min-w-0'>
          <div className='sb-table__primary'>{item.variantName}</div>
          <div className='sb-table__secondary'>
            {item.categoryName || 'Chưa phân nhóm'} · {item.unit}
          </div>
        </div>
      )
    },
    {
      key: 'systemQuantity',
      title: 'Tồn hệ thống',
      width: 130,
      align: 'num',
      render: (item) => (
        <span className='text-text-body font-medium'>{formatStocktakeQuantity(Number(item.systemQuantity))}</span>
      )
    },
    {
      key: 'actualQuantity',
      title: 'Số đếm thực tế',
      width: 160,
      render: (item) => (
        <NumberInput
          size='sm'
          decimals={COUNT_DECIMALS}
          min={0}
          value={entries[item.variantId] ?? null}
          onChange={(value) => updateEntry(item.variantId, value)}
          onInvalidChange={(message) => setCountError(item.variantId, message)}
          disabled={!isEditable || isSaving}
          placeholder='Chưa nhập'
          aria-label={`Số đếm thực tế ${item.variantName}`}
        />
      )
    },
    {
      key: 'difference',
      title: 'Chênh lệch',
      width: 120,
      align: 'num',
      render: (item) => {
        const actual = entries[item.variantId]
        // Chênh lệch = thực tế − hệ thống; dòng chưa nhập không có chênh lệch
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

  const canSubmit = isEditable && !hasChanges && !hasCountError && enteredCount > 0
  const submitHint = hasCountError
    ? 'Sửa số đếm đang nhập sai trước khi gửi duyệt'
    : hasChanges
      ? 'Hãy lưu số đếm trước khi gửi duyệt'
      : enteredCount === 0
        ? 'Cần nhập ít nhất một số đếm thực tế'
        : ''

  return (
    <Dialog
      open={Boolean(stocktakeId)}
      onClose={onClose}
      size='xl'
      icon='audit'
      title='Chi tiết phiếu kiểm kê'
      description={summary ? <span className='sb-mono'>{summary.code}</span> : 'Đang tải phiếu kiểm kê'}
      footer={
        <>
          {/* Nhóm bên trái: đóng và xóa nháp; nhóm bên phải: thao tác chính đặt cuối */}
          <div className='mr-auto flex flex-wrap gap-2'>
            <Button onClick={onClose}>Đóng</Button>
            {summary?.status === 'DRAFT' && (
              <Button variant='danger-ghost' icon='delete' onClick={() => onDelete(summary)}>
                Xóa phiếu nháp
              </Button>
            )}
          </div>
          {summary && (
            <div className='flex flex-wrap gap-2'>
              {isEditable && (
                <>
                  <Button
                    icon='save'
                    loading={isSaving}
                    disabled={!hasChanges || hasCountError}
                    onClick={() => void handleSave()}
                  >
                    Lưu số đếm
                  </Button>
                  <Button
                    variant='primary'
                    icon='send'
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
                  <Button variant='danger' icon='close-circle' onClick={() => onReject(summary)}>
                    Từ chối
                  </Button>
                  <Button variant='primary' icon='check-circle' onClick={() => onApprove(summary.id)}>
                    Duyệt và điều chỉnh tồn
                  </Button>
                </>
              )}
            </div>
          )}
        </>
      }
    >
      <div className='flex flex-col gap-4'>
        {isLoading && !detail ? (
          <StateView kind='loading' compact />
        ) : loadError ? (
          <Alert
            tone='danger'
            title='Không tải được chi tiết phiếu kiểm kê'
            actions={
              <Button size='sm' icon='reload' onClick={() => setReloadKey((key) => key + 1)}>
                Thử lại
              </Button>
            }
          >
            {loadError}
          </Alert>
        ) : detail && summary ? (
          <>
            <DescriptionList
              layout='stacked'
              items={[
                { label: 'Mã phiếu', value: <span className='sb-mono font-semibold'>{summary.code}</span> },
                { label: 'Trạng thái', value: <StatusBadge kind='stocktake' status={summary.status} /> },
                { label: 'Kho', value: summary.warehouseName },
                {
                  label: 'Ngày kiểm kê',
                  value: <span className='sb-num'>{formatStocktakeDate(summary.stocktakeDate)}</span>
                },
                { label: 'Người lập', value: summary.createdByName || '—' },
                { label: 'Người duyệt', value: summary.approvedByName || '—' },
                { label: 'Ghi chú', value: summary.note || 'Không có ghi chú' }
              ]}
            />

            {summary.status === 'REJECTED' && summary.rejectReason && (
              <Alert tone='danger' title='Phiếu đã bị từ chối'>
                {summary.rejectReason}
              </Alert>
            )}

            {isEditable && (
              <Alert
                tone={hasChanges ? 'warning' : 'info'}
                title={hasChanges ? 'Có số đếm chưa được lưu' : 'Nhập số đếm thực tế cho từng biến thể'}
              >
                {hasChanges
                  ? 'Bấm "Lưu số đếm" trước khi gửi duyệt để tránh mất dữ liệu vừa nhập.'
                  : 'Dòng để trống được xem là chưa kiểm kê và sẽ không điều chỉnh tồn kho khi duyệt.'}
              </Alert>
            )}

            <div className='flex flex-wrap items-end justify-between gap-2'>
              <div className='flex items-center gap-2'>
                <span className='text-text-strong font-semibold'>Danh sách biến thể</span>
                <Tag tone='success'>
                  {enteredCount}/{detail.items.length} đã nhập
                </Tag>
              </div>
              <Field label='Nhóm sản phẩm' htmlFor='stocktake-detail-category' className='w-full sm:w-64'>
                <Select
                  id='stocktake-detail-category'
                  value={categoryId ?? ''}
                  onChange={(event) => changeCategory(event.target.value)}
                  placeholder='Tất cả nhóm sản phẩm'
                  options={categories.map((category) => ({ value: category.id, label: category.name }))}
                />
              </Field>
            </div>

            <div className='rounded-card border-border-subtle overflow-hidden border'>
              <DataTable<StocktakeItem>
                rowKey='id'
                columns={columns}
                rows={visibleItems}
                compact
                maxHeight={380}
                empty={
                  <StateView
                    compact
                    kind={categoryId ? 'no-results' : 'empty'}
                    title={
                      categoryId
                        ? 'Không có biến thể nào thuộc nhóm sản phẩm đã chọn'
                        : 'Kho chưa có biến thể sản phẩm nào để kiểm kê'
                    }
                  />
                }
              />
              {hasCountError && (
                <div className='border-border-subtle flex flex-col gap-1 border-t px-[18px] py-2' role='alert'>
                  {countErrorItems.map((item) => (
                    <span key={item.variantId} className='sb-field__error'>
                      <Icon name='exclamation-circle' size={12} />
                      Số đếm {item.variantName}: {countErrors[item.variantId]}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </>
        ) : null}
      </div>
    </Dialog>
  )
}

export default StocktakeDetailModal
