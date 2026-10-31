import { useEffect, useRef } from 'react'
import { useForm } from 'react-hook-form'
import { Alert, Button, Dialog } from '@/shared/design-system'
import type { CreateTaxCategoryRequest } from '@/shared/types/tax-category.type'
import { toFormValues } from './tax-category-form.util'
import type { TaxCategoryFormModalProps, TaxCategoryFormValues, TaxCategoryInputField } from './tax-category-form.type'
import TaxCategoryBasicFields from './components/tax-category-basic-fields'
import TaxCategoryValidityFields from './components/tax-category-validity-fields'

const TaxCategoryFormModal = ({ open, category, onCancel, onSubmit }: TaxCategoryFormModalProps) => {
  const isEditing = Boolean(category)
  const {
    control,
    handleSubmit,
    reset,
    setValue,
    getValues,
    setError,
    clearErrors,
    watch,
    formState: { errors, isSubmitting }
  } = useForm<TaxCategoryFormValues>({ defaultValues: toFormValues(category) })
  const effectiveFrom = watch('effectiveFrom')
  const descriptionLength = watch('description')?.length ?? 0

  // Ô thuế suất và ô ngày cho null cả khi trống lẫn khi gõ sai; câu lỗi của chữ gõ sai giữ ở đây để luật kiểm tra
  // chặn lưu. Dùng ref vì Enter có thể gửi form ngay sau khi ô báo lỗi, trước khi kịp render lại.
  const inputErrors = useRef<Partial<Record<TaxCategoryInputField, string | null>>>({})
  const getInputError = (name: TaxCategoryInputField) => inputErrors.current[name] ?? null
  const handleInputInvalid = (name: TaxCategoryInputField, message: string | null) => {
    const previous = inputErrors.current[name]
    inputErrors.current[name] = message
    if (message) setError(name, { type: 'input', message })
    else if (previous) clearErrors(name)
  }

  useEffect(() => {
    if (!open) return
    inputErrors.current = {}
    reset(toFormValues(category))
  }, [open, category, reset])

  const applyPreset = (rate: number) => {
    // Chọn nhanh thay cả chữ gõ sai trong ô, nên bỏ lỗi cũ trước khi kiểm tra lại
    inputErrors.current.rate = null
    setValue('rate', rate, { shouldValidate: true, shouldDirty: true })
    if (!getValues('name').trim()) setValue('name', `VAT ${rate}%`, { shouldDirty: true })
  }

  const handleSave = handleSubmit(async (values) => {
    // Luật kiểm tra đã bắt buộc ngày bắt đầu; dòng này chỉ để TypeScript biết giá trị không null
    if (!values.effectiveFrom) return
    const payload: CreateTaxCategoryRequest = {
      name: values.name.trim(),
      rate: Number(values.rate),
      effectiveFrom: values.effectiveFrom.format('YYYY-MM-DD'),
      effectiveTo: values.effectiveTo ? values.effectiveTo.format('YYYY-MM-DD') : null,
      description: values.description.trim()
    }
    const isSaved = await onSubmit(payload, category?.id)
    if (isSaved) onCancel()
  })

  return (
    <Dialog
      open={open}
      size='md'
      icon='tag'
      title={isEditing ? 'Cập nhật mức thuế' : 'Thêm mức thuế mới'}
      description='Mỗi mức thuế gắn với một khoảng thời gian hiệu lực'
      // Đang lưu thì không cho đóng bằng Esc, nền hay nút X (thay maskClosable của Modal cũ)
      onClose={isSubmitting ? undefined : onCancel}
      footer={
        <>
          <Button variant='secondary' onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button variant='primary' type='submit' form='tax-category-form' loading={isSubmitting}>
            {isEditing ? 'Lưu thay đổi' : 'Tạo mức thuế'}
          </Button>
        </>
      }
    >
      <form id='tax-category-form' onSubmit={handleSave} noValidate className='flex flex-col gap-4'>
        <TaxCategoryBasicFields
          control={control}
          errors={errors}
          isEditing={isEditing}
          onApplyPreset={applyPreset}
          getInputError={getInputError}
          onInputInvalid={handleInputInvalid}
        />

        <TaxCategoryValidityFields
          control={control}
          errors={errors}
          isEditing={isEditing}
          category={category}
          effectiveFrom={effectiveFrom}
          descriptionLength={descriptionLength}
          getInputError={getInputError}
          onInputInvalid={handleInputInvalid}
        />

        <Alert tone='info' title='Lưu ý khi xóa'>
          Mức thuế đã được dùng cho sản phẩm hoặc hóa đơn sẽ không bị xóa cứng, hệ thống chỉ đóng hiệu lực từ hôm nay để
          bảo toàn dữ liệu.
        </Alert>
      </form>
    </Dialog>
  )
}

export default TaxCategoryFormModal
