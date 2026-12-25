import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  Button,
  Card,
  DescriptionList,
  IconButton,
  ImagePreview,
  Money,
  StateView,
  StatusBadge,
  Tag,
  type PreviewImage
} from '@/shared/design-system'
import DetailPage from '@/shared/components/detail-page'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import { PRODUCT_WRITE_ROLES, TAX_ALERT_ROLES } from '@/shared/constants/menu.constant'
import { ERP_ACTION_EVENT, type ErpActionDetail } from '@/app/pages/assistant/components/action-cards/erp-action-event'
import { useAssistantPanel } from '@/app/layout/assistant-panel/assistant-panel.context'
import { useDetailCrumb } from '@/app/layout/detail-crumb.context'
import type { ProductImage, ProductVariant } from '@/shared/types/product.type'
import ProductFormModal from '../components/product-form-modal'
import ProductVariantTable from '../components/product-variant-table'
import useProductDetail from '../hooks/use-product-detail'
import useProductCategories from '../hooks/use-product-categories'
import useProductActions from '../hooks/use-product-actions'
import {
  countBelowMinimum,
  formatFileSize,
  formatStock,
  formatTaxRate,
  getStockStatus,
  getStockTone,
  getStockValue
} from '../product.util'

const toPreview = (image: ProductImage): PreviewImage => ({ src: image.url, alt: image.fileName })

// Đưa ảnh được bấm lên đầu nhưng giữ thứ tự vòng, để ← → trong lớp xem lớn đi qua đủ các ảnh
const rotateFrom = (images: ProductImage[], index: number) =>
  [...images.slice(index), ...images.slice(0, index)].map(toPreview)

// Một biến thể: hiện SKU và mã vạch như UI kit; nhiều biến thể: số biến thể và đơn vị
const describe = (variants: ProductVariant[], unit: string) => {
  if (variants.length !== 1) return `${variants.length} biến thể · ${unit}`
  const [v] = variants
  return (
    <span>
      <span className='sb-mono'>{v.sku}</span>
      {v.barcode && (
        <>
          {' · Mã vạch '}
          <span className='sb-mono'>{v.barcode}</span>
        </>
      )}
    </span>
  )
}

const priceRange = (variants: ProductVariant[]) => {
  const prices = variants.map((v) => Number(v.salePrice))
  if (prices.length === 0) return '—'
  const min = Math.min(...prices)
  const max = Math.max(...prices)
  if (min === max) return <Money value={min} />
  return (
    <span>
      <Money value={min} /> – <Money value={max} />
    </span>
  )
}

/** Trang chi tiết sản phẩm /products/:id theo UI kit ProductDetailScreen */
const ProductDetailPage = () => {
  const { id } = useParams()
  const productId = Number(id)
  const navigate = useNavigate()
  const { user } = useAuthenHook()
  const canWrite = user?.roles.some((role) => PRODUCT_WRITE_ROLES.includes(role)) ?? false
  // Kế toán/chủ doanh nghiệp thấy gợi ý mức VAT của AI trong form (nhóm quyền "tax" của AI)
  const canCheckTax = user?.roles.some((role) => TAX_ALERT_ROLES.includes(role)) ?? false
  const assistantPanel = useAssistantPanel()
  const detail = useProductDetail(productId)
  const categoryState = useProductCategories()
  const actions = useProductActions({ onReload: detail.reload, onGoToFirstPage: () => {} })
  const [tab, setTab] = useState('info')

  // An assistant card changed a product's tax category: show the new value
  const { reload } = detail
  useEffect(() => {
    const onApplied = (event: Event) => {
      if ((event as CustomEvent<ErpActionDetail>).detail?.kind === 'set_product_tax_category') reload()
    }
    window.addEventListener(ERP_ACTION_EVENT, onApplied)
    return () => window.removeEventListener(ERP_ACTION_EVENT, onApplied)
  }, [reload])

  const summary = detail.product?.productSumary
  const variants = detail.product?.productVariantSumaries ?? []
  const images = detail.product?.images ?? []
  useDetailCrumb(summary?.name)

  const primaryIndex = Math.max(
    0,
    images.findIndex((image) => image.isPrimary)
  )
  const belowMinimum = countBelowMinimum(variants)

  const handleDelete = async () => {
    if (summary && (await actions.handleDelete(summary))) navigate('/products', { replace: true })
  }

  const variantCard = (
    <Card flush title='Biến thể' subtitle={`${variants.length} biến thể`}>
      <ProductVariantTable variants={variants} />
    </Card>
  )

  const headerActions = summary && (
    <>
      {assistantPanel && !assistantPanel.open && (
        <Button
          variant='ai'
          icon='robot'
          onClick={() => assistantPanel.openWith([{ id: summary.productId, name: summary.name }])}
        >
          Hỏi trợ lý về sản phẩm này
        </Button>
      )}
      {canWrite && (
        <Button
          icon='edit'
          loading={actions.loadingProductId === summary.productId}
          onClick={() => actions.openEditModal(summary)}
        >
          Sửa
        </Button>
      )}
      {canWrite && <IconButton icon='delete' label='Xóa sản phẩm' variant='danger-ghost' onClick={handleDelete} />}
    </>
  )

  const stockCard = summary && (
    <Card title='Tồn kho' icon='inbox'>
      <div className={`sb-stat__value ${getStockTone(summary.totalQuantity)}`}>
        {formatStock(summary.totalQuantity)}
        <span className='sb-stat__unit'>{summary.unit}</span>
      </div>
      <div className='text-text-muted mt-1 text-xs'>
        Giá trị tồn: <Money value={getStockValue(variants)} />
      </div>
      {belowMinimum > 0 && (
        <div className='mt-2 text-xs font-medium text-amber-700'>{belowMinimum} biến thể dưới mức tối thiểu</div>
      )}
    </Card>
  )

  return (
    <>
      <DetailPage
        status={detail.status}
        backTo='/products'
        backLabel='Về danh sách sản phẩm'
        notFoundTitle='Không tìm thấy sản phẩm'
        errorMessage={detail.errorMessage}
        onRetry={detail.retry}
        title={summary?.name}
        meta={summary && <StatusBadge kind='stock' status={getStockStatus(summary.totalQuantity, variants)} />}
        description={summary && describe(variants, summary.unit)}
        actions={headerActions}
        tabs={[
          { value: 'info', label: 'Thông tin' },
          { value: 'variants', label: 'Biến thể', count: variants.length }
        ]}
        tab={tab}
        onTabChange={setTab}
        aside={stockCard}
      >
        {summary &&
          (tab === 'variants' ? (
            variantCard
          ) : (
            <>
              <Card title='Thông tin chung' icon='file-text'>
                <div className='flex gap-5'>
                  <ImagePreview images={rotateFrom(images, primaryIndex)} size={96} />
                  <div className='flex min-w-0 flex-1 flex-col gap-4'>
                    <DescriptionList
                      layout='stacked'
                      items={[
                        { label: 'Nhóm hàng', value: summary.categoryName || 'Chưa phân nhóm' },
                        { label: 'Đơn vị tính', value: summary.unit },
                        {
                          label: 'Mức thuế VAT',
                          value: (
                            <span className='inline-flex items-center gap-1.5'>
                              <Tag tone='info'>{formatTaxRate(summary.taxRate)}</Tag>
                              {summary.taxName || '—'}
                            </span>
                          )
                        },
                        { label: 'Giá bán', value: priceRange(variants) },
                        { label: 'Số biến thể', value: <span className='sb-num'>{variants.length}</span> }
                      ]}
                    />
                    <p className='text-text-secondary text-sm'>{summary.description || 'Chưa có mô tả'}</p>
                  </div>
                </div>
              </Card>

              <Card title={`Hình ảnh (${images.length})`} icon='picture'>
                {images.length === 0 ? (
                  <StateView compact kind='empty' icon='picture' title='Sản phẩm chưa có hình ảnh' />
                ) : (
                  <ul className='flex flex-wrap gap-3'>
                    {images.map((image, index) => (
                      <li key={image.id} className='relative flex w-[120px] flex-col items-center gap-1'>
                        <ImagePreview images={rotateFrom(images, index)} size={120} showCount={false} />
                        {image.isPrimary && (
                          <Tag tone='attention' className='absolute top-1 left-1'>
                            Đại diện
                          </Tag>
                        )}
                        <span className='sb-num text-text-muted max-w-[120px] truncate text-xs'>
                          {formatFileSize(image.fileSize)}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>

              {variantCard}
            </>
          ))}
      </DetailPage>

      <ProductFormModal
        open={actions.isFormOpen}
        product={actions.editingProduct}
        categories={categoryState.categories}
        isCategoryLoading={categoryState.isLoading}
        onCancel={actions.closeFormModal}
        onSubmit={actions.handleFormSubmit}
        onCategoryCreated={categoryState.reload}
        canCheckTax={canCheckTax}
      />
    </>
  )
}

export default ProductDetailPage
