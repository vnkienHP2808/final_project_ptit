import { useEffect, useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { Alert, Button, DescriptionList, Dialog, Field, Money, MoneyInput } from '@/shared/design-system'
import type { PayrollRow, PayrollUpdateRequest } from '@/shared/types/payroll.type'
import { formatCurrency } from '@/shared/utils/number.util'
import { getPayrollDeductions } from '../../payroll.util'

interface PayrollEditFormValues {
  allowance: number | null
  bonus: number | null
  otherDeduction: number | null
}

type PayrollEditField = keyof PayrollEditFormValues

interface PayrollEditModalProps {
  row: PayrollRow | null
  isSaving: boolean
  onCancel: () => void
  onSubmit: (payload: PayrollUpdateRequest) => Promise<boolean>
}

const EMPTY_FORM: PayrollEditFormValues = { allowance: null, bonus: null, otherDeduction: null }

// Ba ô tiền và câu lỗi bắt buộc giữ nguyên như Form.Item cũ
const MONEY_FIELDS: { name: PayrollEditField; label: string; requiredMessage: string }[] = [
  { name: 'allowance', label: 'Phụ cấp', requiredMessage: 'Nhập phụ cấp' },
  { name: 'bonus', label: 'Thưởng', requiredMessage: 'Nhập thưởng' },
  { name: 'otherDeduction', label: 'Khấu trừ khác', requiredMessage: 'Nhập khấu trừ khác' }
]

const FORM_ID = 'payroll-edit-form'

const PayrollEditModal = ({ row, isSaving, onCancel, onSubmit }: PayrollEditModalProps) => {
  const {
    control,
    handleSubmit,
    reset,
    formState: { errors }
  } = useForm<PayrollEditFormValues>({ defaultValues: EMPTY_FORM })
  // MoneyInput trả null cho cả ô trống lẫn chữ gõ sai: giữ câu lỗi gõ sai riêng để khóa nút lưu
  const [invalidFields, setInvalidFields] = useState<Partial<Record<PayrollEditField, string>>>({})

  useEffect(() => {
    setInvalidFields({})
    if (!row) {
      reset(EMPTY_FORM)
      return
    }
    reset({
      allowance: Number(row.allowance),
      bonus: Number(row.bonus),
      otherDeduction: Number(row.otherDeduction)
    })
  }, [row, reset])

  const setInvalidField = (name: PayrollEditField, message: string | null) => {
    setInvalidFields((current) => {
      if ((current[name] ?? null) === message) return current
      const next = { ...current }
      if (message === null) delete next[name]
      else next[name] = message
      return next
    })
  }

  const hasInvalidInput = Object.keys(invalidFields).length > 0
  const deductions = row ? getPayrollDeductions(row) : null

  const handleSave = handleSubmit(async (values) => {
    if (hasInvalidInput) return
    const saved = await onSubmit({
      allowance: Number(values.allowance ?? 0),
      bonus: Number(values.bonus ?? 0),
      otherDeduction: Number(values.otherDeduction ?? 0)
    })
    if (saved) reset(EMPTY_FORM)
  })

  return (
    <Dialog
      open={Boolean(row)}
      size='md'
      icon='edit'
      title={`Sửa lương · ${row?.fullName ?? ''}`}
      // Đang lưu thì không cho đóng bằng Esc, nền hay nút X
      onClose={isSaving ? undefined : onCancel}
      footer={
        <>
          <Button variant='secondary' onClick={onCancel} disabled={isSaving}>
            Hủy
          </Button>
          <Button variant='primary' type='submit' form={FORM_ID} loading={isSaving} disabled={hasInvalidInput}>
            Lưu thay đổi
          </Button>
        </>
      }
    >
      {row && (
        <div className='flex flex-col gap-4'>
          <div className='rounded-card border-border-subtle bg-surface-subtle border px-4 py-3'>
            <div className='text-text-strong font-semibold'>{row.fullName}</div>
            <div className='text-text-secondary mt-0.5 text-xs'>
              <span className='sb-mono'>{row.employeeCode}</span> · {row.standardDays} ngày công chuẩn ·{' '}
              {Number(row.workDays)} công thực tế
            </div>
          </div>

          <DescriptionList
            layout='stacked'
            items={[
              { label: 'Tổng thu nhập', value: <Money value={Number(row.totalIncome)} /> },
              { label: 'Bảo hiểm', value: <Money value={-(deductions?.insurance ?? 0)} /> },
              { label: 'Thuế TNCN', value: <Money value={-(deductions?.tax ?? 0)} /> },
              { label: 'Khấu trừ khác', value: <Money value={-(deductions?.other ?? 0)} /> },
              {
                label: 'Tổng khấu trừ',
                value: <Money value={-(deductions?.total ?? 0)} tone='negative' strong />
              },
              {
                label: 'Thực nhận hiện tại',
                value: <Money value={Number(row.netSalary)} tone='positive' strong />
              }
            ]}
          />

          <div className='rounded-card border-border-subtle bg-surface-subtle text-text-secondary border px-4 py-3 text-sm'>
            <span className='text-text-body font-medium'>Cách tính: </span>
            {formatCurrency(Number(row.totalIncome))} − {formatCurrency(deductions?.total ?? 0)} ={' '}
            <span className='text-status-success-fg font-semibold'>{formatCurrency(Number(row.netSalary))}</span>
          </div>

          <form id={FORM_ID} onSubmit={handleSave} noValidate className='grid gap-4 sm:grid-cols-3'>
            {MONEY_FIELDS.map((field) => {
              const id = `payroll-edit-${field.name}`
              const message = invalidFields[field.name] ?? errors[field.name]?.message
              return (
                <Field key={field.name} label={field.label} htmlFor={id} required error={message}>
                  <Controller
                    control={control}
                    name={field.name}
                    rules={{ required: field.requiredMessage }}
                    render={({ field: { value, onChange, onBlur, ref } }) => (
                      <MoneyInput
                        ref={ref}
                        id={id}
                        value={value}
                        onChange={onChange}
                        onBlur={onBlur}
                        onInvalidChange={(invalid) => setInvalidField(field.name, invalid)}
                        error={Boolean(message)}
                      />
                    )}
                  />
                </Field>
              )
            })}
          </form>

          <Alert tone='info' title='Các khoản khấu trừ được tính lại ngay sau khi lưu'>
            Thực nhận = Tổng thu nhập − Bảo hiểm − Thuế TNCN − Khấu trừ khác. Khấu trừ khác không được vượt quá giới hạn
            theo quy tắc lương đang hiệu lực (tối đa 30% phần lương còn lại sau bảo hiểm và thuế).
          </Alert>
        </div>
      )}
    </Dialog>
  )
}

export default PayrollEditModal
