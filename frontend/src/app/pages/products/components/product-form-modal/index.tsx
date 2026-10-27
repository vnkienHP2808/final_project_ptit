import { useEffect, useRef, useState } from 'react'
import {
  Alert,
  Button,
  Card,
  Flex,
  Image,
  Input,
  InputNumber,
  Modal,
  Select,
  Table,
  Tag,
  Typography,
  Upload,
  type UploadFile,
  type UploadProps
} from 'antd'
import type { ColumnsType } from 'antd/es/table'
import {
  DeleteOutlined,
  InboxOutlined,
  PlusOutlined,
  ShoppingOutlined,
  StarFilled,
  UndoOutlined
} from '@ant-design/icons'
import FormField from '@/shared/components/form-field'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import categoryService from '@/shared/services/category.service'
import taxCategoryService from '@/shared/services/tax-category.service'
import type { Category, CreateCategoryRequest } from '@/shared/types/category.type'
import type {
  CreateProductRequest,
  ProductDetail,
  ProductImage,
  UpdateProductRequest
} from '@/shared/types/product.type'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import CategoryFormModal from '../category-form-modal'
import { formatFileSize, formatStock, parseAttributes } from '../../product.util'

interface ProductFormModalProps {
  open: boolean
  /** Có giá trị = mở form ở chế độ sửa */
  product?: ProductDetail | null
  categories: Category[]
  isCategoryLoading: boolean
  onCancel: () => void
  onSubmit: (submission: { payload: CreateProductRequest | UpdateProductRequest; images: File[] }) => Promise<boolean>
  /** Gọi sau khi tạo nhóm hàng nhanh để trang cha tải lại danh sách nhóm */
  onCategoryCreated: () => void
}

interface VariantRow {
  key: string
  id?: number
  sku: string
  barcode: string
  // Barcode gốc từ API (có thể null) để biết có cần gửi yêu cầu xóa barcode hay không
  originalBarcode?: string | null
  variantName: string
  costPrice: number | null
  salePrice: number | null
  minimumStock: number | null
  attributesText: string
}

let rowKeySeed = 0

const createEmptyVariant = (): VariantRow => ({
  key: `variant-row-${rowKeySeed++}`,
  sku: '',
  barcode: '',
  variantName: '',
  costPrice: null,
  salePrice: null,
  minimumStock: 0,
  attributesText: ''
})

const normalizeMoney = (value: number | null) => (value === null ? null : Math.round(value * 100) / 100)

const ProductFormModal = ({
  open,
  product,
  categories,
  isCategoryLoading,
  onCancel,
  onSubmit,
  onCategoryCreated
}: ProductFormModalProps) => {
  const isEditMode = Boolean(product)

  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [unit, setUnit] = useState('')
  const [categoryId, setCategoryId] = useState<number | undefined>(undefined)
  const [taxCategoryId, setTaxCategoryId] = useState<number | undefined>(undefined)
  const [variants, setVariants] = useState<VariantRow[]>([createEmptyVariant()])
  const [removedVariantIds, setRemovedVariantIds] = useState<number[]>([])

  const [existingImages, setExistingImages] = useState<ProductImage[]>([])
  const [deletedImageIds, setDeletedImageIds] = useState<number[]>([])
  const [primaryImageId, setPrimaryImageId] = useState<number | undefined>(undefined)
  const [newImages, setNewImages] = useState<UploadFile[]>([])

  const [taxCategories, setTaxCategories] = useState<TaxCategory[]>([])
  const [isTaxLoading, setIsTaxLoading] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  // Tạo nhanh nhóm hàng ngay trong form sản phẩm, không cần rời màn hình
  const [isCategoryFormOpen, setCategoryFormOpen] = useState(false)
  const { showSuccess, showError } = useNotificationHook()

  // Vùng nội dung cuộn của modal, dùng để đưa cảnh báo ở đầu form vào tầm nhìn
  const contentRef = useRef<HTMLDivElement>(null)

  const showFormError = (message: string) => {
    setFormError(message)
    requestAnimationFrame(() => {
      contentRef.current?.parentElement?.scrollTo({ top: 0, behavior: 'smooth' })
    })
  }

  const clearFormError = () => setFormError(null)

  const handleCreateCategory = async (payload: CreateCategoryRequest) => {
    try {
      const response = await categoryService.create(payload)
      showSuccess(response.data.message)
      onCategoryCreated()
      // Chọn luôn nhóm vừa tạo để người dùng không phải mở lại select
      setCategoryId(response.data.data.id)
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  useEffect(() => {
    if (!open) {
      setCategoryFormOpen(false)
      return
    }

    setFormError(null)
    setRemovedVariantIds([])
    setDeletedImageIds([])
    setNewImages([])
    setTaxCategoryId(undefined)

    if (product) {
      const summary = product.productSumary
      setName(summary.name)
      setDescription(summary.description ?? '')
      setUnit(summary.unit)
      setCategoryId(summary.categoryId ?? undefined)
      setVariants(
        product.productVariantSumaries.map((variant) => ({
          key: `variant-row-${rowKeySeed++}`,
          id: variant.productVariantId,
          sku: variant.sku ?? '',
          barcode: variant.barcode ?? '',
          originalBarcode: variant.barcode,
          variantName: variant.variantName ?? '',
          costPrice: Number(variant.costPrice),
          salePrice: Number(variant.salePrice),
          minimumStock: Number(variant.minimumStock ?? 0),
          attributesText: variant.attributes ? JSON.stringify(variant.attributes) : ''
        }))
      )
      setExistingImages(product.images)
      setPrimaryImageId(product.images.find((image) => image.isPrimary)?.id)
      return
    }

    setName('')
    setDescription('')
    setUnit('')
    setCategoryId(undefined)
    setVariants([createEmptyVariant()])
    setExistingImages([])
    setPrimaryImageId(undefined)
  }, [open, product])

  useEffect(() => {
    if (!open) return
    let isCancelled = false

    const fetchTaxCategories = async () => {
      setIsTaxLoading(true)
      try {
        const response = await taxCategoryService.getList(0, 50)
        if (isCancelled) return
        setTaxCategories(response.data.data.content)
      } catch (error) {
        if (!isCancelled) setFormError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsTaxLoading(false)
      }
    }

    void fetchTaxCategories()
    return () => {
      isCancelled = true
    }
  }, [open])

  // Sản phẩm chi tiết chỉ trả taxName/taxRate nên khớp lại danh mục VAT theo thuế suất
  useEffect(() => {
    if (!open || taxCategoryId || taxCategories.length === 0) return

    if (product) {
      if (product.productSumary.taxCategoryId) {
        setTaxCategoryId(product.productSumary.taxCategoryId)
        return
      }
      const rate = product.productSumary.taxRate
      const matched = taxCategories.find((tax) => Number(tax.rate) === Number(rate))
      if (matched) setTaxCategoryId(matched.id)
      return
    }

    const defaultTax = taxCategories.find((tax) => Number(tax.rate) === 0) ?? taxCategories[0]
    if (defaultTax) setTaxCategoryId(defaultTax.id)
  }, [open, product, taxCategories, taxCategoryId])

  const updateVariant = (key: string, patch: Partial<VariantRow>) => {
    setVariants((current) => current.map((row) => (row.key === key ? { ...row, ...patch } : row)))
    clearFormError()
  }

  const handleAddVariant = () => {
    setVariants((current) => [...current, createEmptyVariant()])
    clearFormError()
  }

  const handleRemoveVariant = (row: VariantRow) => {
    if (variants.length === 1) {
      showFormError('Sản phẩm phải có ít nhất một biến thể')
      return
    }
    if (row.id) setRemovedVariantIds((current) => [...current, row.id as number])
    setVariants((current) => current.filter((item) => item.key !== row.key))
  }

  const handleRestoreVariant = (variantId: number) => {
    if (!product) return
    const variant = product.productVariantSumaries.find((item) => item.productVariantId === variantId)
    if (!variant) return

    setRemovedVariantIds((current) => current.filter((id) => id !== variantId))
    setVariants((current) => [
      ...current,
      {
        key: `variant-row-${rowKeySeed++}`,
        id: variant.productVariantId,
        sku: variant.sku ?? '',
        barcode: variant.barcode ?? '',
        originalBarcode: variant.barcode,
        variantName: variant.variantName ?? '',
        costPrice: Number(variant.costPrice),
        salePrice: Number(variant.salePrice),
        minimumStock: Number(variant.minimumStock ?? 0),
        attributesText: variant.attributes ? JSON.stringify(variant.attributes) : ''
      }
    ])
  }

  const handleToggleDeleteImage = (image: ProductImage) => {
    const isDeleted = deletedImageIds.includes(image.id)
    setDeletedImageIds((current) => (isDeleted ? current.filter((id) => id !== image.id) : [...current, image.id]))
    if (!isDeleted && primaryImageId === image.id) setPrimaryImageId(undefined)
  }

  const uploadProps: UploadProps = {
    multiple: true,
    accept: 'image/*',
    listType: 'picture-card',
    fileList: newImages,
    beforeUpload: () => false,
    onChange: ({ fileList }) => setNewImages(fileList.slice(0, 10))
  }

  const validate = () => {
    if (!name.trim()) return 'Vui lòng nhập tên sản phẩm'
    if (!unit.trim()) return 'Vui lòng nhập đơn vị tính'
    if (!taxCategoryId) return 'Vui lòng chọn mức VAT áp dụng'
    if (variants.length === 0) return 'Sản phẩm phải có ít nhất một biến thể'

    const skus = variants.map((row) => row.sku.trim())
    const barcodes = variants.map((row) => row.barcode.trim())
    if (skus.some((sku) => !sku)) return 'Mỗi biến thể cần có SKU'
    // Barcode của biến thể cũ có thể null trong dữ liệu seed; chỉ bắt buộc với biến thể mới
    const hasMissingBarcode = variants.some((row) => (!isEditMode || !row.id) && !row.barcode.trim())
    if (hasMissingBarcode) {
      return isEditMode ? 'Biến thể mới cần có mã vạch' : 'Mỗi biến thể cần có mã vạch'
    }
    if (new Set(skus).size !== skus.length) return 'SKU giữa các biến thể không được trùng nhau'
    const filledBarcodes = barcodes.filter((barcode) => Boolean(barcode))
    if (new Set(filledBarcodes).size !== filledBarcodes.length) {
      return 'Mã vạch giữa các biến thể không được trùng nhau'
    }

    for (const row of variants) {
      if (!row.variantName.trim()) return 'Mỗi biến thể cần có tên'
      if (row.costPrice === null || row.costPrice < 0) return 'Giá vốn phải lớn hơn hoặc bằng 0'
      if (row.salePrice === null || row.salePrice < 0) return 'Giá bán phải lớn hơn hoặc bằng 0'
      if (row.minimumStock !== null && row.minimumStock < 0) return 'Tồn tối thiểu không được âm'
      try {
        parseAttributes(row.attributesText)
      } catch (error) {
        return error instanceof Error ? error.message : 'Thuộc tính không hợp lệ'
      }
    }

    return null
  }

  const handleSubmit = async () => {
    const errorMessage = validate()
    if (errorMessage) {
      showFormError(errorMessage)
      return
    }

    const parsedVariants = variants.map((row) => {
      const barcode = row.barcode.trim()
      return {
        id: row.id,
        sku: row.sku.trim(),
        // Biến thể cũ đang không có barcode thì bỏ trống field để backend giữ nguyên null
        barcode: row.id && !barcode && !row.originalBarcode ? undefined : barcode,
        variantName: row.variantName.trim(),
        attributes: parseAttributes(row.attributesText),
        costPrice: row.costPrice as number,
        salePrice: row.salePrice as number,
        minimumStock: row.minimumStock ?? 0
      }
    })

    const payload: CreateProductRequest | UpdateProductRequest = product
      ? {
          name: name.trim(),
          description: description.trim(),
          categoryId: categoryId ?? null,
          unit: unit.trim(),
          taxCategoryId,
          variants: parsedVariants,
          deleteVariantIds: removedVariantIds,
          deleteImageIds: deletedImageIds,
          primaryImageId
        }
      : {
          productRequest: {
            name: name.trim(),
            description: description.trim() || undefined,
            categoryId: categoryId ?? null,
            unit: unit.trim(),
            taxCategoryId: taxCategoryId as number
          },
          createProductVariants: parsedVariants.map((variant) => ({
            sku: variant.sku,
            barcode: variant.barcode ?? '',
            variantName: variant.variantName,
            attributes: variant.attributes,
            costPrice: variant.costPrice,
            salePrice: variant.salePrice,
            minimumStock: variant.minimumStock
          }))
        }

    const files = newImages.flatMap((file) => (file.originFileObj ? [file.originFileObj as File] : []))

    setIsSubmitting(true)
    try {
      const isSaved = await onSubmit({ payload, images: files })
      if (isSaved) onCancel()
    } finally {
      setIsSubmitting(false)
    }
  }

  const columns: ColumnsType<VariantRow> = [
    {
      title: 'SKU',
      key: 'sku',
      width: 120,
      render: (_, row) => (
        <Input
          size='small'
          value={row.sku}
          onChange={(event) => updateVariant(row.key, { sku: event.target.value })}
          maxLength={50}
          placeholder='VD: NW-500'
        />
      )
    },
    {
      title: 'Mã vạch',
      key: 'barcode',
      width: 130,
      render: (_, row) => (
        <Input
          size='small'
          value={row.barcode}
          onChange={(event) => updateVariant(row.key, { barcode: event.target.value })}
          maxLength={50}
          placeholder='Mã quét POS'
        />
      )
    },
    {
      title: 'Tên biến thể',
      key: 'variantName',
      width: 150,
      render: (_, row) => (
        <Input
          size='small'
          value={row.variantName}
          onChange={(event) => updateVariant(row.key, { variantName: event.target.value })}
          maxLength={255}
          placeholder='VD: Chai 500ml'
        />
      )
    },
    {
      title: 'Giá vốn',
      key: 'costPrice',
      width: 115,
      render: (_, row) => (
        <InputNumber
          size='small'
          value={row.costPrice}
          onChange={(value) => updateVariant(row.key, { costPrice: normalizeMoney(value) })}
          min={0}
          step={1000}
          addonAfter='đ'
          className='!w-full'
        />
      )
    },
    {
      title: 'Giá bán',
      key: 'salePrice',
      width: 115,
      render: (_, row) => (
        <InputNumber
          size='small'
          value={row.salePrice}
          onChange={(value) => updateVariant(row.key, { salePrice: normalizeMoney(value) })}
          min={0}
          step={1000}
          addonAfter='đ'
          className='!w-full'
        />
      )
    },
    {
      title: 'Tồn tối thiểu',
      key: 'minimumStock',
      width: 105,
      render: (_, row) => (
        <InputNumber
          size='small'
          value={row.minimumStock}
          onChange={(value) => updateVariant(row.key, { minimumStock: normalizeMoney(value) })}
          min={0}
          step={1}
          className='!w-full'
        />
      )
    },
    {
      title: 'Thuộc tính (JSON)',
      key: 'attributes',
      width: 150,
      render: (_, row) => (
        <Input
          size='small'
          value={row.attributesText}
          onChange={(event) => updateVariant(row.key, { attributesText: event.target.value })}
          placeholder='{"volume_ml": 500}'
        />
      )
    },
    {
      title: '',
      key: 'remove',
      width: 44,
      align: 'center',
      fixed: 'right',
      render: (_, row) => (
        <Button
          type='text'
          danger
          icon={<DeleteOutlined />}
          onClick={() => handleRemoveVariant(row)}
          disabled={isSubmitting}
          aria-label='Xóa biến thể'
        />
      )
    }
  ]

  const removedVariants = product
    ? product.productVariantSumaries.filter((variant) => removedVariantIds.includes(variant.productVariantId))
    : []

  return (
    <Modal
      open={open}
      onCancel={onCancel}
      width={1180}
      maskClosable={!isSubmitting}
      styles={{ body: { maxHeight: '72vh', overflowY: 'auto' } }}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-orange-50 text-orange-600'>
            <ShoppingOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>{isEditMode ? 'Cập nhật sản phẩm' : 'Thêm sản phẩm mới'}</div>
            <div className='text-xs font-normal text-slate-500'>
              {isEditMode
                ? `Sửa thông tin, biến thể và hình ảnh · ${product?.productSumary.name ?? ''}`
                : 'Sản phẩm cần ít nhất một biến thể; ảnh đầu tiên sẽ là ảnh đại diện.'}
            </div>
          </div>
        </Flex>
      }
      footer={
        <Flex justify='flex-end' gap={8}>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button type='primary' loading={isSubmitting} onClick={handleSubmit}>
            {isEditMode ? 'Lưu thay đổi' : 'Tạo sản phẩm'}
          </Button>
        </Flex>
      }
    >
      <div ref={contentRef} className='mt-4 flex flex-col gap-4'>
        {formError && <Alert type='error' showIcon message={formError} />}

        <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
          <FormField label='Tên sản phẩm' required>
            <Input
              value={name}
              onChange={(event) => {
                setName(event.target.value)
                clearFormError()
              }}
              maxLength={255}
              placeholder='VD: Nước suối đóng chai'
            />
          </FormField>

          <FormField label='Đơn vị tính' required>
            <Input
              value={unit}
              onChange={(event) => {
                setUnit(event.target.value)
                clearFormError()
              }}
              maxLength={50}
              placeholder='VD: chai, hộp, gói'
            />
          </FormField>

          <FormField label='Nhóm sản phẩm' hint='Không bắt buộc; dùng để lọc và áp trần chiết khấu.'>
            <Flex gap={8}>
              <Select<number | undefined>
                allowClear
                value={categoryId}
                onChange={setCategoryId}
                loading={isCategoryLoading}
                placeholder='Chọn nhóm sản phẩm'
                className='flex-1'
                options={categories.map((category) => ({ value: category.id, label: category.name }))}
              />
              <Button
                icon={<PlusOutlined />}
                onClick={() => setCategoryFormOpen(true)}
                disabled={isSubmitting}
                title='Tạo nhóm hàng mới'
              >
                Nhóm mới
              </Button>
            </Flex>
          </FormField>

          <FormField label='Mức VAT' required hint='Chỉ chọn được mức thuế đang hiệu lực hôm nay.'>
            <Select<number | undefined>
              value={taxCategoryId}
              onChange={(value) => {
                setTaxCategoryId(value)
                clearFormError()
              }}
              loading={isTaxLoading}
              placeholder='Chọn mức VAT'
              status={formError && !taxCategoryId ? 'error' : undefined}
              options={taxCategories.map((tax) => ({
                value: tax.id,
                label: `${tax.name} (${Number(tax.rate)}%)`
              }))}
            />
          </FormField>
        </div>

        <FormField label='Mô tả' hint='Tối đa 1000 ký tự.'>
          <Input.TextArea
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            rows={2}
            maxLength={1000}
            showCount
            placeholder='Mô tả ngắn về sản phẩm (không bắt buộc)'
          />
        </FormField>

        <Card
          size='small'
          className='!rounded-xl !border-slate-200'
          title={
            <Flex align='center' justify='space-between' gap={8} wrap>
              <Flex align='center' gap={8}>
                <span>Biến thể sản phẩm</span>
              </Flex>
              <Button size='small' icon={<PlusOutlined />} onClick={handleAddVariant} disabled={isSubmitting}>
                Thêm biến thể
              </Button>
            </Flex>
          }
        >
          <Flex
            gap={16}
            wrap
            className='mb-3 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600'
          >
            <span>
              Tổng biến thể: <strong>{variants.length}</strong>
            </span>
            <span>
              Tổng tồn kho hiện tại: <strong>{formatStock(product?.productSumary.totalQuantity ?? 0)}</strong>
            </span>
          </Flex>

          <Table<VariantRow>
            rowKey='key'
            columns={columns}
            dataSource={variants}
            pagination={false}
            size='small'
            tableLayout='fixed'
          />

          {removedVariants.length > 0 && (
            <Alert
              className='mt-3'
              type='warning'
              showIcon
              message={`${removedVariants.length} biến thể sẽ bị xóa khi lưu`}
              description={
                <Flex gap={6} wrap>
                  {removedVariants.map((variant) => (
                    <Tag
                      key={variant.productVariantId}
                      closable
                      closeIcon={<UndoOutlined />}
                      onClose={(event) => {
                        event.preventDefault()
                        handleRestoreVariant(variant.productVariantId)
                      }}
                    >
                      {variant.variantName} · {variant.sku}
                    </Tag>
                  ))}
                </Flex>
              }
            />
          )}
        </Card>

        <Card size='small' className='!rounded-xl !border-slate-200' title='Hình ảnh sản phẩm'>
          {existingImages.length > 0 && (
            <div className='mb-4'>
              <Typography.Text className='mb-2 block text-xs font-medium text-slate-500'>
                Ảnh hiện có · chọn ảnh đại diện hoặc xóa
              </Typography.Text>
              <Flex gap={12} wrap>
                {existingImages.map((image) => {
                  const isDeleted = deletedImageIds.includes(image.id)
                  const isPrimary = primaryImageId === image.id
                  return (
                    <div
                      key={image.id}
                      className={`relative w-[130px] rounded-xl border p-2 ${
                        isDeleted ? 'border-rose-200 bg-rose-50/60 opacity-60' : 'border-slate-200'
                      }`}
                    >
                      <Image
                        src={image.url}
                        alt={image.fileName}
                        width={110}
                        height={90}
                        className='rounded-lg object-cover'
                        preview={!isDeleted}
                      />
                      <div className='mt-1 truncate text-center text-[11px] text-slate-500'>
                        {formatFileSize(image.fileSize)}
                      </div>
                      <Flex justify='center' gap={4} className='mt-1'>
                        <Button
                          size='small'
                          type={isPrimary ? 'primary' : 'text'}
                          icon={<StarFilled />}
                          onClick={() => setPrimaryImageId(image.id)}
                          disabled={isDeleted}
                          aria-label='Đặt làm ảnh đại diện'
                        />
                        <Button
                          size='small'
                          type='text'
                          danger={!isDeleted}
                          icon={<DeleteOutlined />}
                          onClick={() => handleToggleDeleteImage(image)}
                          aria-label={isDeleted ? 'Hoàn tác xóa ảnh' : 'Xóa ảnh'}
                        />
                      </Flex>
                      {isPrimary && !isDeleted && (
                        <Tag color='orange' className='!absolute top-1 left-1 !mr-0 text-[10px]'>
                          Đại diện
                        </Tag>
                      )}
                    </div>
                  )
                })}
              </Flex>
            </div>
          )}

          <Upload {...uploadProps}>
            <div className='flex flex-col items-center gap-1 text-slate-500'>
              <InboxOutlined className='text-xl' />
              <span className='text-xs'>Chọn ảnh</span>
            </div>
          </Upload>
          <div className='mt-2 text-xs text-slate-400'>
            Tối đa 10 ảnh mỗi lần lưu, hỗ trợ JPG/PNG/WEBP. Ảnh đầu tiên là ảnh đại diện khi tạo mới.
          </div>
        </Card>

        <CategoryFormModal
          open={isCategoryFormOpen}
          onCancel={() => setCategoryFormOpen(false)}
          onSubmit={handleCreateCategory}
        />
      </div>
    </Modal>
  )
}

export default ProductFormModal
