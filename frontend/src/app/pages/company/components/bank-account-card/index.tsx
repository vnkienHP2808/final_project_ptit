import { useEffect, useState, type ReactNode } from 'react'
import { Alert, AutoComplete, Button, Card, Flex, Input, Tag } from 'antd'
import {
  BankOutlined,
  CheckCircleOutlined,
  CreditCardOutlined,
  ExclamationCircleOutlined,
  SaveOutlined,
  UserOutlined
} from '@ant-design/icons'
import { Controller, useForm } from 'react-hook-form'
import { BANKS, findBankByBin } from '@/shared/constants/bank.constant'
import type { Company, UpdateBankAccountRequest } from '@/shared/types/company.type'

interface BankAccountCardProps {
  company: Company
  onSave: (payload: UpdateBankAccountRequest) => Promise<boolean>
}

interface FormFieldProps {
  label: string
  error?: string
  hint?: string
  children: ReactNode
}

const FormField = ({ label, error, hint, children }: FormFieldProps) => {
  return (
    <label className='flex flex-col gap-1.5'>
      <span className='text-sm font-medium text-slate-700'>{label}</span>
      {children}
      {error ? (
        <span className='text-xs text-red-500'>{error}</span>
      ) : hint ? (
        <span className='text-xs text-slate-400'>{hint}</span>
      ) : null}
    </label>
  )
}

const toFormValues = (company: Company): UpdateBankAccountRequest => ({
  bankBin: company.bankBin ?? '',
  accountNo: company.bankAccountNo ?? '',
  accountName: company.bankAccountName ?? ''
})

const BANK_SELECT_OPTIONS = BANKS.map((bank) => ({
  value: bank.bin,
  label: `${bank.name} • ${bank.bin}`
}))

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
      title={
        <Flex align='center' gap={8}>
          <BankOutlined className='text-blue-600' />
          <span>Tài khoản nhận chuyển khoản</span>
        </Flex>
      }
      extra={
        <Flex align='center' gap={4} wrap>
          {company.bankConfigured && configuredBank && <Tag color='blue'>{configuredBank.name}</Tag>}
          {company.bankConfigured ? (
            <Tag color='green' icon={<CheckCircleOutlined />}>
              Đã cấu hình
            </Tag>
          ) : (
            <Tag color='orange' icon={<ExclamationCircleOutlined />}>
              Chưa cấu hình
            </Tag>
          )}
        </Flex>
      }
    >
      {!company.bankConfigured && (
        <Alert
          className='mb-4'
          type='warning'
          showIcon
          message='Chưa có tài khoản nhận chuyển khoản'
          description='Điền thông tin bên dưới để có thể tạo mã VietQR khi khách thanh toán bằng chuyển khoản.'
        />
      )}

      <form onSubmit={handleSave} noValidate className='flex flex-col gap-4'>
        <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
          <FormField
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
                const displayValue = matchedBank
                  ? `${matchedBank.name} • ${matchedBank.bin}`
                  : field.value

                const handleInputChange = (input: string) => {
                  if (!input) {
                    field.onChange('')
                    return
                  }
                  // Người dùng gõ/chọn chuỗi có chứa mã BIN 6 số -> chỉ lưu mã BIN
                  const bin = input.match(/\d{6}/)?.[0]
                  field.onChange(bin ?? input)
                }

                return (
                  <AutoComplete
                    {...field}
                    value={displayValue}
                    onChange={handleInputChange}
                    onSelect={(value: string) => field.onChange(value)}
                    options={BANK_SELECT_OPTIONS}
                    filterOption={(inputValue, option) =>
                      String(option?.label ?? '')
                        .toLowerCase()
                        .includes(inputValue.trim().toLowerCase())
                    }
                    placeholder='Ví dụ: MB Bank hoặc 970422'
                    allowClear
                    status={errors.bankBin ? 'error' : undefined}
                  />
                )
              }}
            />
          </FormField>

          <FormField label='Số tài khoản' error={errors.accountNo?.message} hint='Từ 6 đến 19 chữ số.'>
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
                  prefix={<CreditCardOutlined className='text-slate-400' />}
                  placeholder='Ví dụ: 190006123456'
                  inputMode='numeric'
                  maxLength={19}
                  status={errors.accountNo ? 'error' : undefined}
                  onChange={(event) => field.onChange(event.target.value.replace(/\D/g, ''))}
                />
              )}
            />
          </FormField>
        </div>

        <FormField
          label='Tên chủ tài khoản'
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
                prefix={<UserOutlined className='text-slate-400' />}
                placeholder='Ví dụ: CÔNG TY TNHH SMALLBIZ'
                maxLength={100}
                status={errors.accountName ? 'error' : undefined}
              />
            )}
          />
        </FormField>

        <Flex justify='flex-end' gap={8}>
          <Button onClick={() => reset(toFormValues(company))} disabled={!isDirty || isSubmitting}>
            Hoàn tác
          </Button>
          <Button type='primary' htmlType='submit' icon={<SaveOutlined />} loading={isSubmitting} disabled={!isDirty}>
            Lưu tài khoản
          </Button>
        </Flex>
      </form>
    </Card>
  )
}

export default BankAccountCard
