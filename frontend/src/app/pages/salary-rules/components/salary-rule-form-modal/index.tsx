import { useEffect } from 'react'
import { Alert, Button, Flex, Modal, Typography } from 'antd'
import { InfoCircleOutlined, SettingOutlined } from '@ant-design/icons'
import { useForm } from 'react-hook-form'
import type { CreateSalaryRuleRequest } from '@/shared/types/salary-rule.type'
import { SALARY_RULE_KEY_META, SALARY_RULE_TYPE_META } from '../../salary-rule.constant'
import { toFormValues } from './salary-rule-form.util'
import type { SalaryRuleFormModalProps, SalaryRuleFormValues } from './salary-rule-form.type'
import SalaryRuleSelection from './components/salary-rule-selection'
import SalaryRuleValueField from './components/salary-rule-value-field'
import SalaryRuleValidityFields from './components/salary-rule-validity-fields'

const SalaryRuleFormModal = ({ open, rule, onCancel, onSubmit }: SalaryRuleFormModalProps) => {
  const isEditing = Boolean(rule)
  const {
    control,
    handleSubmit,
    reset,
    setValue,
    watch,
    formState: { errors, isSubmitting }
  } = useForm<SalaryRuleFormValues>({ defaultValues: toFormValues(rule) })

  const selectedKey = watch('ruleKey')
  const effectiveFrom = watch('effectiveFrom')
  const selectedMeta = selectedKey ? SALARY_RULE_KEY_META[selectedKey] : null
  const unit = rule?.unit ?? selectedMeta?.unit ?? 'VND'
  const typeMeta = selectedMeta ? SALARY_RULE_TYPE_META[selectedMeta.type] : null

  useEffect(() => {
    if (open) reset(toFormValues(rule))
  }, [open, rule, reset])

  const handleSave = handleSubmit(async (values) => {
    if (!values.ruleKey || values.ruleValue === null) return

    const payload: CreateSalaryRuleRequest = {
      ruleKey: values.ruleKey,
      ruleValue: values.ruleValue,
      effectiveFrom: values.effectiveFrom.format('YYYY-MM-DD'),
      effectiveTo: values.effectiveTo ? values.effectiveTo.format('YYYY-MM-DD') : null,
      description: values.description.trim()
    }
    const isSaved = await onSubmit(payload, rule?.id)
    if (isSaved) onCancel()
  })

  return (
    <Modal
      open={open}
      onCancel={onCancel}
      width={640}
      maskClosable={!isSubmitting}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-blue-50 text-blue-600'>
            <SettingOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>{isEditing ? 'Cập nhật quy tắc' : 'Thêm quy tắc mới'}</div>
            <div className='text-xs font-normal text-slate-500'>Tham số dùng để tính bảng lương theo kỳ</div>
          </div>
        </Flex>
      }
      footer={
        <Flex justify='flex-end' gap={8}>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button type='primary' loading={isSubmitting} onClick={handleSave}>
            {isEditing ? 'Lưu thay đổi' : 'Tạo quy tắc'}
          </Button>
        </Flex>
      }
    >
      <form onSubmit={handleSave} noValidate className='mt-4 flex flex-col gap-4'>
        <SalaryRuleSelection
          control={control}
          errors={errors}
          isEditing={isEditing}
          rule={rule}
          selectedMeta={selectedMeta}
          typeMeta={typeMeta}
          unit={unit}
          onRuleKeyChange={() => setValue('ruleValue', null, { shouldValidate: true })}
        />

        <SalaryRuleValueField control={control} errors={errors} unit={unit} />

        <SalaryRuleValidityFields control={control} errors={errors} effectiveFrom={effectiveFrom} />

        <Alert
          type='info'
          showIcon
          icon={<InfoCircleOutlined />}
          message='Quy tắc cùng mã không được chồng khoảng hiệu lực'
          description='Nếu cần đổi giá trị theo thời gian, hãy đóng quy tắc cũ và tạo quy tắc mới với ngày bắt đầu phù hợp để giữ lại lịch sử tính lương.'
        />

        <Typography.Text className='text-xs text-slate-400'>
          Hệ thống tự suy ra nhóm và đơn vị từ mã quy tắc. Chỉ Kế toán và Chủ doanh nghiệp được thay đổi tham số này.
        </Typography.Text>
      </form>
    </Modal>
  )
}

export default SalaryRuleFormModal
