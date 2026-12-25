import { useEffect, useRef } from 'react'
import { Controller, useFieldArray, useForm } from 'react-hook-form'
import dayjs, { type Dayjs } from 'dayjs'
import {
  Alert,
  Button,
  DatePicker,
  Dialog,
  Field,
  Input,
  MoneyInput,
  NumberInput,
  Textarea
} from '@/shared/design-system'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import type { CreateTaxPolicyRequest, TaxBracketRequest, TaxPolicy } from '@/shared/types/tax-policy.type'

interface TaxPolicyFormModalProps {
  open: boolean
  policy: TaxPolicy | null
  onCancel: () => void
  onSubmit: (payload: CreateTaxPolicyRequest, id?: number) => Promise<boolean>
}

interface TaxBracketFormValue {
  lowerBound: number | null
  upperBound: number | null
  rate: number | null
}

interface TaxPolicyFormValues {
  name: string
  effectiveFrom: Dayjs | null
  effectiveTo: Dayjs | null
  description: string
  brackets: TaxBracketFormValue[]
}

type BracketColumn = keyof TaxBracketFormValue

const FORM_ID = 'tax-policy-form'

const DEFAULT_BRACKETS: TaxBracketFormValue[] = [{ lowerBound: 0, upperBound: null, rate: 5 }]

const toFormValues = (policy: TaxPolicy | null): TaxPolicyFormValues => {
  if (!policy) {
    return {
      name: '',
      effectiveFrom: dayjs(),
      effectiveTo: null,
      description: '',
      brackets: DEFAULT_BRACKETS.map((bracket) => ({ ...bracket }))
    }
  }

  return {
    name: policy.name,
    effectiveFrom: dayjs(policy.effectiveFrom),
    effectiveTo: policy.effectiveTo ? dayjs(policy.effectiveTo) : null,
    description: policy.description ?? '',
    brackets: policy.brackets
      .slice()
      .sort((a, b) => a.bracketOrder - b.bracketOrder)
      .map((bracket) => ({
        lowerBound: Number(bracket.lowerBound),
        upperBound: bracket.upperBound == null ? null : Number(bracket.upperBound),
        rate: Number(bracket.rate) * 100
      }))
  }
}

const validateBrackets = (brackets: TaxBracketFormValue[]): TaxBracketRequest[] => {
  if (!brackets || brackets.length === 0) {
    throw new Error('Biểu thuế phải có ít nhất một bậc')
  }

  const normalized = brackets
    .map((bracket, index) => {
      if (bracket.lowerBound == null || bracket.rate == null) {
        throw new Error(`Bậc ${index + 1}: giới hạn dưới và thuế suất không được để trống`)
      }

      const lowerBound = Number(bracket.lowerBound)
      // Quy ước cũ: ô "Đến" để trống hoặc bằng 0 là không giới hạn.
      const upperBound = bracket.upperBound == null || bracket.upperBound === 0 ? null : Number(bracket.upperBound)

      if (upperBound != null && upperBound <= lowerBound) {
        throw new Error(`Bậc ${index + 1}: giới hạn trên phải lớn hơn giới hạn dưới`)
      }
      if (bracket.rate < 0 || bracket.rate > 100) {
        throw new Error(`Bậc ${index + 1}: thuế suất phải nằm trong khoảng 0–100%`)
      }
      return {
        lowerBound,
        upperBound,
        rate: Number(bracket.rate) / 100
      }
    })
    .sort((a, b) => a.lowerBound - b.lowerBound)

  if (normalized[0].lowerBound !== 0) {
    throw new Error('Bậc đầu tiên phải bắt đầu từ 0')
  }

  normalized.forEach((bracket, index) => {
    const isLast = index === normalized.length - 1
    if (!isLast && bracket.upperBound == null) {
      throw new Error(`Bậc ${index + 1}: chỉ bậc cuối cùng được để trống giới hạn trên`)
    }
    if (isLast && bracket.upperBound != null) {
      throw new Error('Bậc cuối cùng phải để trống giới hạn trên')
    }
    if (!isLast && normalized[index + 1].lowerBound !== bracket.upperBound) {
      throw new Error(`Bậc ${index + 2} phải bắt đầu từ ${bracket.upperBound}`)
    }
  })

  return normalized
}

const TaxPolicyFormModal = ({ open, policy, onCancel, onSubmit }: TaxPolicyFormModalProps) => {
  const { showError } = useNotificationHook()
  const isEditing = Boolean(policy)
  const {
    control,
    register,
    handleSubmit,
    reset,
    getValues,
    setError,
    clearErrors,
    formState: { errors, isSubmitting }
  } = useForm<TaxPolicyFormValues>({ defaultValues: toFormValues(policy) })
  const { fields, append, remove } = useFieldArray({ control, name: 'brackets' })

  // Câu lỗi của chữ gõ sai trong ô số / ô ngày (cả hai đều cho null như ô trống), theo tên ô hoặc
  // `${id bậc}:${cột}`. Dùng ref để luật validate đọc được ngay cả khi ô vừa báo lỗi trong cùng cú bấm "Lưu"
  const inputErrors = useRef<Record<string, string>>({})
  const reportInputError = (key: string, message: string | null, clear: () => void, show: (text: string) => void) => {
    const previous = inputErrors.current[key]
    if (message) {
      inputErrors.current[key] = message
      show(message)
    } else {
      delete inputErrors.current[key]
      if (previous) clear()
    }
  }

  const handleDateInvalid = (name: 'effectiveFrom' | 'effectiveTo', message: string | null) =>
    reportInputError(
      name,
      message,
      () => clearErrors(name),
      (text) => setError(name, { type: 'input', message: text })
    )

  const handleBracketInvalid = (fieldId: string, index: number, column: BracketColumn, message: string | null) =>
    reportInputError(
      `${fieldId}:${column}`,
      message,
      () => clearErrors(`brackets.${index}.${column}`),
      (text) => setError(`brackets.${index}.${column}`, { type: 'input', message: text })
    )

  useEffect(() => {
    if (!open) return
    inputErrors.current = {}
    reset(toFormValues(policy))
  }, [open, policy, reset])

  const handleAddBracket = () => {
    const brackets = getValues('brackets')
    const last = brackets?.[brackets.length - 1]
    append({
      lowerBound: last?.upperBound ?? 0,
      upperBound: null,
      rate: 5
    })
  }

  const handleRemoveBracket = (fieldId: string, index: number) => {
    for (const column of ['lowerBound', 'upperBound', 'rate'] as BracketColumn[]) {
      delete inputErrors.current[`${fieldId}:${column}`]
    }
    remove(index)
  }

  const handleFinish = handleSubmit(async (values) => {
    try {
      const brackets = validateBrackets(values.brackets)
      if (!values.effectiveFrom) return
      const payload: CreateTaxPolicyRequest = {
        name: values.name.trim(),
        effectiveFrom: values.effectiveFrom.format('YYYY-MM-DD'),
        effectiveTo: values.effectiveTo ? values.effectiveTo.format('YYYY-MM-DD') : null,
        description: values.description?.trim() || undefined,
        brackets
      }
      const isSaved = await onSubmit(payload, policy?.id)
      if (isSaved) onCancel()
    } catch (error) {
      showError(error instanceof Error ? error.message : 'Dữ liệu biểu thuế không hợp lệ')
    }
  })

  return (
    <Dialog
      open={open}
      size='lg'
      // Như bản cũ (maskClosable={false}): bấm nhầm ra ngoài không làm mất các bậc thuế đang nhập
      closeOnBackdrop={false}
      title={isEditing ? 'Cập nhật biểu thuế TNCN' : 'Thêm biểu thuế TNCN'}
      description='Mỗi dòng là một bậc lũy tiến: thu nhập tính thuế bắt đầu, kết thúc và thuế suất tương ứng.'
      onClose={isSubmitting ? undefined : onCancel}
      footer={
        <>
          <Button variant='secondary' onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button variant='primary' type='submit' form={FORM_ID} loading={isSubmitting}>
            {isEditing ? 'Lưu thay đổi' : 'Tạo biểu thuế'}
          </Button>
        </>
      }
    >
      <form id={FORM_ID} onSubmit={handleFinish} noValidate className='flex flex-col gap-4'>
        <div className='grid grid-cols-2 gap-3 md:grid-cols-[minmax(0,14fr)_minmax(0,5fr)_minmax(0,5fr)]'>
          <Field
            label='Tên biểu thuế'
            htmlFor='tax-policy-name'
            required
            error={errors.name?.message}
            className='col-span-2 md:col-span-1'
          >
            <Input
              id='tax-policy-name'
              maxLength={100}
              placeholder='Ví dụ: Biểu thuế TNCN từ 01/07/2026'
              data-autofocus
              error={Boolean(errors.name)}
              {...register('name', { required: 'Nhập tên biểu thuế' })}
            />
          </Field>

          <Field label='Hiệu lực từ' htmlFor='tax-policy-from' required error={errors.effectiveFrom?.message}>
            <Controller
              control={control}
              name='effectiveFrom'
              rules={{
                validate: (value) => inputErrors.current.effectiveFrom ?? (value ? true : 'Chọn ngày bắt đầu'),
                deps: 'effectiveTo'
              }}
              render={({ field }) => (
                <DatePicker
                  id='tax-policy-from'
                  value={field.value}
                  onChange={field.onChange}
                  onInvalidChange={(message) => handleDateInvalid('effectiveFrom', message)}
                  error={Boolean(errors.effectiveFrom)}
                />
              )}
            />
          </Field>

          <Field label='Hiệu lực đến' htmlFor='tax-policy-to' error={errors.effectiveTo?.message}>
            <Controller
              control={control}
              name='effectiveTo'
              rules={{
                validate: (value, formValues) => {
                  // Chữ gõ sai cũng cho null như ô trống: không được lưu thành "không giới hạn"
                  if (inputErrors.current.effectiveTo) return inputErrors.current.effectiveTo
                  const from = formValues.effectiveFrom
                  if (value && from && value.isBefore(from, 'day')) return 'Phải sau ngày bắt đầu'
                  return true
                }
              }}
              render={({ field }) => (
                <DatePicker
                  id='tax-policy-to'
                  value={field.value}
                  onChange={field.onChange}
                  onInvalidChange={(message) => handleDateInvalid('effectiveTo', message)}
                  placeholder='Không giới hạn'
                  error={Boolean(errors.effectiveTo)}
                />
              )}
            />
          </Field>
        </div>

        <Field label='Mô tả / căn cứ pháp lý' htmlFor='tax-policy-description'>
          <Textarea
            id='tax-policy-description'
            rows={2}
            maxLength={500}
            placeholder='Ví dụ: Biểu thuế 5 bậc theo Luật 109/2025/QH15'
            {...register('description')}
          />
        </Field>

        <div className='flex flex-col gap-2'>
          <div>
            <div className='text-text-strong text-sm font-semibold'>Các bậc thuế</div>
            <div className='text-text-muted mt-1 text-xs'>
              Bậc đầu tiên bắt đầu từ 0. Bậc cuối cùng để trống “Đến” để thể hiện không giới hạn.
            </div>
          </div>

          {fields.map((field, index) => {
            const bracketErrors = errors.brackets?.[index]
            const idPrefix = `tax-bracket-${field.id}`
            return (
              <div
                key={field.id}
                role='group'
                aria-label={`Bậc ${index + 1}`}
                className='border-border-subtle bg-surface-subtle rounded-control border p-3'
              >
                <div className='mb-2 flex items-center justify-between gap-2'>
                  <span className='text-text-body text-sm font-medium'>Bậc {index + 1}</span>
                  <Button
                    variant='danger-ghost'
                    size='sm'
                    icon='delete'
                    aria-label={`Xóa bậc ${index + 1}`}
                    disabled={fields.length === 1}
                    onClick={() => handleRemoveBracket(field.id, index)}
                  >
                    Xóa
                  </Button>
                </div>

                <div className='grid grid-cols-1 gap-2 sm:grid-cols-3'>
                  <Field
                    label='Thu nhập tính thuế từ'
                    htmlFor={`${idPrefix}-lower`}
                    required
                    error={bracketErrors?.lowerBound?.message}
                  >
                    <Controller
                      control={control}
                      name={`brackets.${index}.lowerBound`}
                      rules={{
                        validate: (value) =>
                          inputErrors.current[`${field.id}:lowerBound`] ?? (value === null ? 'Nhập mức bắt đầu' : true)
                      }}
                      render={({ field: input }) => (
                        <MoneyInput
                          id={`${idPrefix}-lower`}
                          ref={input.ref}
                          value={input.value}
                          onChange={input.onChange}
                          onBlur={input.onBlur}
                          onInvalidChange={(message) => handleBracketInvalid(field.id, index, 'lowerBound', message)}
                          error={Boolean(bracketErrors?.lowerBound)}
                        />
                      )}
                    />
                  </Field>

                  <Field
                    label='Thu nhập tính thuế đến'
                    htmlFor={`${idPrefix}-upper`}
                    error={bracketErrors?.upperBound?.message}
                  >
                    <Controller
                      control={control}
                      name={`brackets.${index}.upperBound`}
                      rules={{ validate: () => inputErrors.current[`${field.id}:upperBound`] ?? true }}
                      render={({ field: input }) => (
                        <MoneyInput
                          id={`${idPrefix}-upper`}
                          ref={input.ref}
                          value={input.value}
                          onChange={input.onChange}
                          onBlur={input.onBlur}
                          onInvalidChange={(message) => handleBracketInvalid(field.id, index, 'upperBound', message)}
                          placeholder='Không giới hạn'
                          error={Boolean(bracketErrors?.upperBound)}
                        />
                      )}
                    />
                  </Field>

                  <Field label='Thuế suất' htmlFor={`${idPrefix}-rate`} required error={bracketErrors?.rate?.message}>
                    <Controller
                      control={control}
                      name={`brackets.${index}.rate`}
                      rules={{
                        validate: (value) =>
                          inputErrors.current[`${field.id}:rate`] ?? (value === null ? 'Nhập thuế suất' : true)
                      }}
                      render={({ field: input }) => (
                        // Không đặt min/max: thuế suất ngoài 0–100 vẫn vào kiểm tra bậc để báo đúng câu lỗi cũ
                        <NumberInput
                          id={`${idPrefix}-rate`}
                          ref={input.ref}
                          value={input.value}
                          onChange={input.onChange}
                          onBlur={input.onBlur}
                          onInvalidChange={(message) => handleBracketInvalid(field.id, index, 'rate', message)}
                          decimals={2}
                          suffix='%'
                          error={Boolean(bracketErrors?.rate)}
                        />
                      )}
                    />
                  </Field>
                </div>

                <div className='text-text-muted mt-1 text-xs'>
                  {index === 0 ? 'Bắt đầu từ 0đ.' : `Nên bắt đầu đúng bằng mức kết thúc của bậc ${index}.`}
                </div>
              </div>
            )
          })}

          <Button variant='secondary' icon='plus' block onClick={handleAddBracket}>
            Thêm bậc thuế
          </Button>
        </div>

        <Alert tone='info'>
          Các khoảng hiệu lực không được chồng lấn. Khi tính lương, hệ thống chọn biểu thuế có hiệu lực tại ngày cuối kỳ
          lương; kỳ cũ vẫn giữ biểu thuế lịch sử.
        </Alert>
      </form>
    </Dialog>
  )
}

export default TaxPolicyFormModal
