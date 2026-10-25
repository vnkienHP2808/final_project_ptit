import { useEffect } from 'react'
import { Alert, Button, Flex, Modal, Typography } from 'antd'
import { InfoCircleOutlined, PercentageOutlined, TagOutlined } from '@ant-design/icons'
import { useForm } from 'react-hook-form'
import type { CreateTaxCategoryRequest } from '@/shared/types/tax-category.type'
import { toFormValues } from './tax-category-form.util'
import type { TaxCategoryFormModalProps, TaxCategoryFormValues } from './tax-category-form.type'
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
    watch,
    formState: { errors, isSubmitting }
  } = useForm<TaxCategoryFormValues>({ defaultValues: toFormValues(category) })
  const effectiveFrom = watch('effectiveFrom')

  useEffect(() => {
    if (open) reset(toFormValues(category))
  }, [open, category, reset])

  const applyPreset = (rate: number) => {
    setValue('rate', rate, { shouldValidate: true, shouldDirty: true })
    if (!getValues('name').trim()) setValue('name', `VAT ${rate}%`, { shouldDirty: true })
  }

  const handleSave = handleSubmit(async (values) => {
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
    <Modal
      open={open}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-blue-50 text-blue-600'>
            <TagOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>{isEditing ? 'Cập nhật mức thuế' : 'Thêm mức thuế mới'}</div>
            <div className='text-xs font-normal text-slate-500'>Mỗi mức thuế gắn với một khoảng thời gian hiệu lực</div>
          </div>
        </Flex>
      }
      onCancel={onCancel}
      width={580}
      maskClosable={!isSubmitting}
      footer={
        <Flex justify='flex-end' gap={8}>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button type='primary' loading={isSubmitting} onClick={handleSave}>
            {isEditing ? 'Lưu thay đổi' : 'Tạo mức thuế'}
          </Button>
        </Flex>
      }
    >
      <form onSubmit={handleSave} noValidate className='mt-4 flex flex-col gap-4'>
        <TaxCategoryBasicFields control={control} errors={errors} isEditing={isEditing} onApplyPreset={applyPreset} />

        <TaxCategoryValidityFields
          control={control}
          errors={errors}
          isEditing={isEditing}
          category={category}
          effectiveFrom={effectiveFrom}
        />

        <Alert
          type='info'
          showIcon
          icon={<InfoCircleOutlined />}
          message='Lưu ý khi xóa'
          description='Mức thuế đã được dùng cho sản phẩm hoặc hóa đơn sẽ không bị xóa cứng, hệ thống chỉ đóng hiệu lực từ hôm nay để bảo toàn dữ liệu.'
        />

        <Typography.Text className='flex items-center gap-1.5 text-xs text-slate-400'>
          <PercentageOutlined />
          Thuế suất được dùng để tính tiền thuế trên hóa đơn bán hàng.
        </Typography.Text>
      </form>
    </Modal>
  )
}

export default TaxCategoryFormModal
