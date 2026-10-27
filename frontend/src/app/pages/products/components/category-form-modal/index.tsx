import { useEffect } from 'react'
import { Button, Flex, Input, InputNumber, Modal, Typography } from 'antd'
import { FolderOutlined } from '@ant-design/icons'
import { Controller, useForm } from 'react-hook-form'
import FormField from '@/shared/components/form-field'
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
    handleSubmit,
    reset,
    formState: { errors, isSubmitting }
  } = useForm<CategoryFormValues>({ defaultValues: { name: '', maxDiscountRate: null } })

  useEffect(() => {
    if (!open) return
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
    <Modal
      open={open}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-orange-50 text-orange-600'>
            <FolderOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>{isEditing ? 'Cập nhật nhóm hàng' : 'Thêm nhóm hàng mới'}</div>
            <div className='text-xs font-normal text-slate-500'>
              Nhóm hàng dùng để lọc sản phẩm và áp trần chiết khấu khi bán hàng.
            </div>
          </div>
        </Flex>
      }
      onCancel={onCancel}
      width={520}
      maskClosable={!isSubmitting}
      footer={
        <Flex justify='flex-end' gap={8}>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button type='primary' loading={isSubmitting} onClick={handleSave}>
            {isEditing ? 'Lưu thay đổi' : 'Tạo nhóm hàng'}
          </Button>
        </Flex>
      }
    >
      <form onSubmit={handleSave} noValidate className='mt-4 flex flex-col gap-4'>
        <FormField label='Tên nhóm hàng' required error={errors.name?.message}>
          <Controller
            name='name'
            control={control}
            rules={{
              validate: (value) => value.trim().length > 0 || 'Vui lòng nhập tên nhóm hàng'
            }}
            render={({ field }) => (
              <Input
                {...field}
                maxLength={100}
                placeholder='VD: Thực phẩm, Đồ uống, Điện tử'
                autoFocus
                status={errors.name ? 'error' : undefined}
              />
            )}
          />
        </FormField>

        <FormField
          label='Trần chiết khấu'
          error={errors.maxDiscountRate?.message}
          hint='Phần trăm chiết khấu tối đa cho nhóm. Để trống nếu không giới hạn.'
        >
          <Controller
            name='maxDiscountRate'
            control={control}
            rules={{
              validate: (value) =>
                value === null || (value >= 0 && value <= 100) || 'Trần chiết khấu phải trong khoảng 0–100%'
            }}
            render={({ field }) => (
              <InputNumber
                value={field.value ?? undefined}
                onChange={(value) => field.onChange(value ?? null)}
                onBlur={field.onBlur}
                min={0}
                max={100}
                step={1}
                placeholder='Không giới hạn'
                addonAfter='%'
                className='w-full'
                status={errors.maxDiscountRate ? 'error' : undefined}
              />
            )}
          />
        </FormField>

        <Typography.Text className='text-xs text-slate-400'>
          Sản phẩm chưa gán nhóm vẫn bán bình thường, chỉ không được lọc theo nhóm.
        </Typography.Text>
      </form>
    </Modal>
  )
}

export default CategoryFormModal
