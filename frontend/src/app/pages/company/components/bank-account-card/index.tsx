import { useEffect, useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { Alert, Button, Card, Combobox, Field, Input, Tag } from '@/shared/design-system'
import { BANKS, findBankByBin, type BankInfo } from '@/shared/constants/bank.constant'
import type { Company, UpdateBankAccountRequest } from '@/shared/types/company.type'

interface BankAccountCardProps {
  company: Company
  onSave: (payload: UpdateBankAccountRequest) => Promise<boolean>
}

const toFormValues = (company: Company): UpdateBankAccountRequest => ({
  bankBin: company.bankBin ?? '',
  accountNo: company.bankAccountNo ?? '',
  accountName: company.bankAccountName ?? ''
})

const bankLabel = (bank: BankInfo) => `${bank.name} • ${bank.bin}`

const BankAccountCard = ({ company, onSave }: BankAccountCardProps) => {
  const {
    control,
    handleSubmit,
    reset,
    watch,
    formState: { errors, isDirty }
  } = useForm<UpdateBankAccountRequest>({ defaultValues: toFormValues(company) })
  const [isSubmitting, setIsSubmitting] = useState(false)
  const matchedBank = findBankByBin(watch('bankBin'))
  const configuredBank = findBankByBin(company.bankBin)

  // Hồ sơ đổi (lần đầu tải hoặc sau khi lưu) thì đưa form về đúng dữ liệu mới
  useEffect(() => {
    reset(toFormValues(company))
  }, [company, reset])

  const handleSave = handleSubmit(async (values) => {
    const payload: UpdateBankAccountRequest = { ...values, accountName: values.accountName.trim() }
    setIsSubmitting(true)
    try {
      const isSaved = await onSave(payload)
      if (isSaved) reset(payload)
    } finally {
      setIsSubmitting(false)
    }
  })

  return (
    <Card
      icon='bank'
      title='Tài khoản nhận chuyển khoản'
      actions={
        <div className='flex flex-wrap items-center gap-1'>
          {company.bankConfigured && configuredBank && <Tag tone='info'>{configuredBank.name}</Tag>}
          {company.bankConfigured ? (
            <Tag tone='success' icon='check-circle'>
              Đã cấu hình
            </Tag>
          ) : (
            <Tag tone='warning' icon='exclamation-circle'>
              Chưa cấu hình
            </Tag>
          )}
        </div>
      }
    >
      {!company.bankConfigured && (
        <div className='mb-4'>
          <Alert tone='warning' title='Chưa có tài khoản nhận chuyển khoản'>
            Điền thông tin bên dưới để có thể tạo mã VietQR khi khách thanh toán bằng chuyển khoản.
          </Alert>
        </div>
      )}

      <form onSubmit={handleSave} noValidate className='flex flex-col gap-4'>
        <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
          <Field
            label='Ngân hàng'
            error={errors.bankBin?.message}
            hint='Chọn tên ngân hàng trong danh sách hoặc nhập mã BIN 6 số.'
          >
            <Controller
              control={control}
              name='bankBin'
              rules={{
                required: 'Vui lòng chọn ngân hàng hoặc nhập mã BIN',
                pattern: { value: /^\d{6}$/, message: 'Mã BIN phải gồm đúng 6 chữ số' }
              }}
              render={({ field }) => {
                // Mã BIN khớp ngân hàng trong danh sách thì hiện "Tên • BIN", không thì hiện đúng chữ đã gõ
                const displayValue = matchedBank ? bankLabel(matchedBank) : field.value

                const handleTextChange = (input: string) => {
                  if (!input) {
                    field.onChange('')
                    return
                  }
                  // Người dùng gõ/chọn chuỗi có chứa mã BIN 6 số -> chỉ lưu mã BIN
                  const bin = input.match(/\d{6}/)?.[0]
                  field.onChange(bin ?? input)
                }

                return (
                  <Combobox<BankInfo>
                    aria-label='Ngân hàng'
                    freeText
                    text={displayValue}
                    onTextChange={handleTextChange}
                    value={matchedBank ?? null}
                    // Chọn gợi ý thì lưu mã BIN. Gõ chữ khác nhãn đã chọn (onChange(null)) đã được onTextChange xử lý
                    onChange={(bank) => {
                      if (bank) field.onChange(bank.bin)
                    }}
                    options={BANKS}
                    getLabel={bankLabel}
                    getKey={(bank) => bank.bin}
                    placeholder='Ví dụ: MB Bank hoặc 970422'
                    error={Boolean(errors.bankBin)}
                  />
                )
              }}
            />
          </Field>

          <Field
            label='Số tài khoản'
            htmlFor='bank-account-no'
            error={errors.accountNo?.message}
            hint='Từ 6 đến 19 chữ số.'
          >
            <Controller
              control={control}
              name='accountNo'
              rules={{
                required: 'Vui lòng nhập số tài khoản',
                pattern: { value: /^[0-9]{6,19}$/, message: 'Số tài khoản phải gồm 6–19 chữ số' }
              }}
              render={({ field }) => (
                <Input
                  {...field}
                  id='bank-account-no'
                  icon='credit-card'
                  placeholder='Ví dụ: 190006123456'
                  inputMode='numeric'
                  maxLength={19}
                  error={Boolean(errors.accountNo)}
                  onChange={(event) => field.onChange(event.target.value.replace(/\D/g, ''))}
                />
              )}
            />
          </Field>
        </div>

        <Field
          label='Tên chủ tài khoản'
          htmlFor='bank-account-name'
          error={errors.accountName?.message}
          hint='Hệ thống tự chuyển thành chữ in hoa, không dấu.'
        >
          <Controller
            control={control}
            name='accountName'
            rules={{
              required: 'Vui lòng nhập tên chủ tài khoản',
              maxLength: { value: 100, message: 'Tên chủ tài khoản tối đa 100 ký tự' },
              validate: (value) => value.trim().length > 0 || 'Vui lòng nhập tên chủ tài khoản'
            }}
            render={({ field }) => (
              <Input
                {...field}
                id='bank-account-name'
                icon='user'
                placeholder='Ví dụ: CÔNG TY TNHH SMALLBIZ'
                maxLength={100}
                error={Boolean(errors.accountName)}
              />
            )}
          />
        </Field>

        <div className='flex justify-end gap-2'>
          <Button onClick={() => reset(toFormValues(company))} disabled={!isDirty || isSubmitting}>
            Hoàn tác
          </Button>
          <Button variant='primary' type='submit' icon='save' loading={isSubmitting} disabled={!isDirty}>
            Lưu tài khoản
          </Button>
        </div>
      </form>
    </Card>
  )
}

export default BankAccountCard
