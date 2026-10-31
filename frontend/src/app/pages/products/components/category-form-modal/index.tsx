import { useEffect, useRef } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { Button, Dialog, Field, Input, NumberInput } from '@/shared/design-system'
import type { Category, CreateCategoryRequest } from '@/shared/types/category.type'

interface CategoryFormValues {
  name: string
  maxDiscountRate: number | null
}

interface CategoryFormModalProps {
  open: boolean
  /** Có giá trị = mở form ở chế độ sửa */
  category?: Category | null
  onCancel: () => void
  onSubmit: (payload: CreateCategoryRequest, id?: number) => Promise<boolean>
}

const CategoryFormModal = ({ open, category, onCancel, onSubmit }: CategoryFormModalProps) => {
  const isEditing = Boolean(category)
  const {
    control,
    register,
    handleSubmit,
    reset,
    setError,
    clearErrors,
    formState: { errors, isSubmitting }
  } = useForm<CategoryFormValues>({ defaultValues: { name: '', maxDiscountRate: null } })

  // Ô "Trần chiết khấu" cho null cả khi trống lẫn khi gõ sai; câu lỗi của chữ gõ sai giữ ở đây để không lưu thành
  // "không giới hạn". Dùng ref vì Enter có thể gửi form ngay sau khi ô báo lỗi, trước khi kịp render lại.
  const rateInputError = useRef<string | null>(null)
  const handleRateInvalid = (message: string | null) => {
    const previous = rateInputError.current
    rateInputError.current = message
    if (message) setError('maxDiscountRate', { type: 'input', message })
    else if (previous) clearErrors('maxDiscountRate')
  }

  useEffect(() => {
    if (!open) return
    rateInputError.current = null
    reset({
      name: category?.name ?? '',
      maxDiscountRate: category?.maxDiscountRate ?? null
    })
  }, [open, category, reset])

  const handleSave = handleSubmit(async (values) => {
    const payload: CreateCategoryRequest = {
      name: values.name.trim(),
      maxDiscountRate: values.maxDiscountRate
    }
    const isSaved = await onSubmit(payload, category?.id)
    if (isSaved) onCancel()
  })

  return (
    <Dialog
      open={open}
      size='sm'
      icon='folder'
      title={isEditing ? 'Cập nhật nhóm hàng' : 'Thêm nhóm hàng mới'}
      description='Nhóm hàng dùng để lọc sản phẩm và áp trần chiết khấu khi bán hàng.'
      onClose={isSubmitting ? undefined : onCancel}
      footer={
        <>
          <Button variant='secondary' onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button variant='primary' type='submit' form='category-form' loading={isSubmitting}>
            {isEditing ? 'Lưu thay đổi' : 'Tạo nhóm hàng'}
          </Button>
        </>
      }
    >
      <form id='category-form' onSubmit={handleSave} noValidate className='flex flex-col gap-4'>
        <Field label='Tên nhóm hàng' htmlFor='category-name' required error={errors.name?.message}>
          <Input
            id='category-name'
            maxLength={100}
            placeholder='VD: Thực phẩm, Đồ uống, Điện tử'
            data-autofocus
            error={Boolean(errors.name)}
            {...register('name', {
              validate: (value) => value.trim().length > 0 || 'Vui lòng nhập tên nhóm hàng'
            })}
          />
        </Field>

        <Field
          label='Trần chiết khấu'
          htmlFor='category-max-discount'
          error={errors.maxDiscountRate?.message}
          hint='Phần trăm chiết khấu tối đa cho nhóm. Để trống nếu không giới hạn.'
        >
          <Controller
            name='maxDiscountRate'
            control={control}
            rules={{
              validate: (value) =>
                rateInputError.current ??
                (value === null || (value >= 0 && value <= 100) || 'Trần chiết khấu phải trong khoảng 0–100%')
            }}
            render={({ field }) => (
              // Không đặt min/max cho ô: số ngoài khoảng vẫn được gửi lên để luật kiểm tra ở trên báo lỗi
              <NumberInput
                id='category-max-discount'
                ref={field.ref}
                value={field.value}
                onChange={field.onChange}
                onBlur={field.onBlur}
                onInvalidChange={handleRateInvalid}
                decimals={2}
                placeholder='Không giới hạn'
                suffix='%'
                error={Boolean(errors.maxDiscountRate)}
              />
            )}
          />
        </Field>

        <p className='text-text-muted text-xs'>
          Sản phẩm chưa gán nhóm vẫn bán bình thường, chỉ không được lọc theo nhóm.
        </p>
      </form>
    </Dialog>
  )
}

export default CategoryFormModal
