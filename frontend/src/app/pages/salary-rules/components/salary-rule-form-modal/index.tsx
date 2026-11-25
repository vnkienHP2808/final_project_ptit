import { useEffect, useRef } from 'react'
import { useForm } from 'react-hook-form'
import { Alert, Button, Dialog } from '@/shared/design-system'
import type { CreateSalaryRuleRequest } from '@/shared/types/salary-rule.type'
import { SALARY_RULE_KEY_META, SALARY_RULE_TYPE_META } from '../../salary-rule.constant'
import { toFormValues } from './salary-rule-form.util'
import type {
  SalaryRuleFormModalProps,
  SalaryRuleFormValues,
  SalaryRuleInputErrors,
  SalaryRuleInputField
} from './salary-rule-form.type'
import SalaryRuleSelection from './components/salary-rule-selection'
import SalaryRuleValueField from './components/salary-rule-value-field'
import SalaryRuleValidityFields from './components/salary-rule-validity-fields'

const FORM_ID = 'salary-rule-form'

const SalaryRuleFormModal = ({ open, rule, onCancel, onSubmit }: SalaryRuleFormModalProps) => {
  const isEditing = Boolean(rule)
  const {
    control,
    register,
    handleSubmit,
    reset,
    setValue,
    setError,
    clearErrors,
    watch,
    formState: { errors, isSubmitting }
  } = useForm<SalaryRuleFormValues>({ defaultValues: toFormValues(rule) })

  const selectedKey = watch('ruleKey')
  const effectiveFrom = watch('effectiveFrom')
  const selectedMeta = selectedKey ? SALARY_RULE_KEY_META[selectedKey] : null
  const unit = rule?.unit ?? selectedMeta?.unit ?? 'VND'
  const typeMeta = selectedMeta ? SALARY_RULE_TYPE_META[selectedMeta.type] : null

  // Câu lỗi của chữ gõ sai trong ô số / ô ngày. Dùng ref vì Enter có thể gửi form ngay sau khi ô báo lỗi,
  // trước khi kịp render lại; luật validate của từng ô đọc ref này trước tiên
  const inputErrors = useRef<SalaryRuleInputErrors>({})
  const handleInvalidChange = (field: SalaryRuleInputField, message: string | null) => {
    const previous = inputErrors.current[field]
    if (message) {
      inputErrors.current[field] = message
      setError(field, { type: 'input', message })
    } else {
      delete inputErrors.current[field]
      if (previous) clearErrors(field)
    }
  }

  useEffect(() => {
    if (!open) return
    inputErrors.current = {}
    reset(toFormValues(rule))
  }, [open, rule, reset])

  const handleSave = handleSubmit(async (values) => {
    if (!values.ruleKey || values.ruleValue === null || !values.effectiveFrom) return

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
    <Dialog
      open={open}
      icon='setting'
      title={isEditing ? 'Cập nhật quy tắc' : 'Thêm quy tắc mới'}
      description='Tham số dùng để tính bảng lương theo kỳ'
      onClose={isSubmitting ? undefined : onCancel}
      footer={
        <>
          <Button variant='secondary' onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button variant='primary' type='submit' form={FORM_ID} loading={isSubmitting}>
            {isEditing ? 'Lưu thay đổi' : 'Tạo quy tắc'}
          </Button>
        </>
      }
    >
      <form id={FORM_ID} onSubmit={handleSave} noValidate className='flex flex-col gap-4'>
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

        <SalaryRuleValueField
          control={control}
          errors={errors}
          unit={unit}
          ruleKey={selectedKey}
          inputErrors={inputErrors}
          onInvalidChange={handleInvalidChange}
        />

        <SalaryRuleValidityFields
          control={control}
          register={register}
          errors={errors}
          effectiveFrom={effectiveFrom}
          inputErrors={inputErrors}
          onInvalidChange={handleInvalidChange}
        />

        <Alert tone='info' title='Quy tắc cùng mã không được chồng khoảng hiệu lực'>
          Nếu cần đổi giá trị theo thời gian, hãy đóng quy tắc cũ và tạo quy tắc mới với ngày bắt đầu phù hợp để giữ lại
          lịch sử tính lương.
        </Alert>
      </form>
    </Dialog>
  )
}

export default SalaryRuleFormModal
