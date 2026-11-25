import { useEffect, useState, type ReactNode } from 'react'
import { Controller, useForm, type RegisterOptions } from 'react-hook-form'
import {
  Alert,
  Button,
  DatePicker,
  Dialog,
  Field,
  Input,
  MoneyInput,
  NumberInput,
  Select,
  Switch
} from '@/shared/design-system'
import type { Employee } from '@/shared/types/employee.type'
import {
  EMPTY_EMPLOYEE_FORM,
  ID_NUMBER_PATTERN,
  PERSONAL_TAX_CODE_PATTERN,
  PHONE_PATTERN,
  contractTypeOptions,
  genderOptions,
  getEmployeeFormValues,
  isValidEmail,
  validateEndDate,
  type EmployeeFormValues
} from '../../employee.util'
import EmployeeAttachments from '../employee-attachments'
import RoleCheckboxGroup from '../role-checkbox-group'

interface EmployeeFormModalProps {
  open: boolean
  /** Nhân viên đang sửa; null khi thêm mới */
  employee: Employee | null
  isSaving: boolean
  onCancel: () => void
  onSubmit: (values: EmployeeFormValues, contractFile: File | null, photoFile: File | null) => Promise<boolean>
}

/** Các ô có thể gõ sai định dạng (ngày, tiền, số): DatePicker/MoneyInput/NumberInput trả null cho cả ô trống lẫn chữ sai */
type TypedField =
  | 'dob'
  | 'startDate'
  | 'endDate'
  | 'insuranceJoinDate'
  | 'baseSalary'
  | 'insuranceSalary'
  | 'dependentsCount'

type TextFieldName =
  | 'fullName'
  | 'idNumber'
  | 'phone'
  | 'email'
  | 'address'
  | 'department'
  | 'position'
  | 'insuranceNo'
  | 'personalTaxCode'
  | 'bankAccount'

const FORM_ID = 'employee-form'

const SectionTitle = ({ children }: { children: ReactNode }) => (
  <div className='text-text-strong text-sm font-semibold'>{children}</div>
)

const EmployeeFormModal = ({ open, employee, isSaving, onCancel, onSubmit }: EmployeeFormModalProps) => {
  const {
    control,
    register,
    handleSubmit,
    reset,
    getValues,
    watch,
    formState: { errors }
  } = useForm<EmployeeFormValues>({ defaultValues: EMPTY_EMPLOYEE_FORM })
  const [contractFile, setContractFile] = useState<File | null>(null)
  const [photoFile, setPhotoFile] = useState<File | null>(null)
  const [invalidFields, setInvalidFields] = useState<Partial<Record<TypedField, string>>>({})
  const createAccount = watch('createAccount')
  const isEditing = Boolean(employee)

  // Mỗi lần mở: điền mặc định (thêm mới) hoặc hồ sơ (sửa), bỏ tệp đã chọn và lỗi gõ sai của lần trước
  useEffect(() => {
    if (!open) return
    reset(getEmployeeFormValues(employee))
    setContractFile(null)
    setPhotoFile(null)
    setInvalidFields({})
  }, [open, employee, reset])

  const setInvalidField = (name: TypedField, message: string | null) => {
    setInvalidFields((current) => {
      if ((current[name] ?? null) === message) return current
      const next = { ...current }
      if (message === null) delete next[name]
      else next[name] = message
      return next
    })
  }

  const hasInvalidInput = Object.keys(invalidFields).length > 0

  const handleSave = handleSubmit(async (values) => {
    if (hasInvalidInput) return
    await onSubmit(values, contractFile, photoFile)
  })

  const errorOf = (name: keyof EmployeeFormValues) =>
    invalidFields[name as TypedField] ?? (errors[name]?.message as string | undefined)

  const dateField = (name: 'dob' | 'startDate' | 'endDate' | 'insuranceJoinDate', label: string, required = false) => {
    const id = `employee-${name}`
    const message = errorOf(name)
    return (
      <Field label={label} htmlFor={id} required={required} error={message}>
        <Controller
          control={control}
          name={name}
          rules={
            name === 'startDate'
              ? { required: 'Chọn ngày bắt đầu', deps: ['endDate'] }
              : name === 'endDate'
                ? { validate: (value) => validateEndDate(value, getValues('startDate')) }
                : undefined
          }
          render={({ field: { value, onChange } }) => (
            <DatePicker
              id={id}
              value={value}
              onChange={onChange}
              onInvalidChange={(invalid) => setInvalidField(name, invalid)}
              error={Boolean(message)}
            />
          )}
        />
      </Field>
    )
  }

  const textField = (
    name: TextFieldName,
    label: string,
    placeholder: string,
    options: RegisterOptions<EmployeeFormValues, TextFieldName> = {},
    extra: { maxLength?: number; required?: boolean; className?: string } = {}
  ) => {
    const id = `employee-${name}`
    const message = errorOf(name)
    return (
      <Field label={label} htmlFor={id} required={extra.required} error={message} className={extra.className}>
        <Input
          id={id}
          placeholder={placeholder}
          maxLength={extra.maxLength}
          error={Boolean(message)}
          {...register(name, options)}
        />
      </Field>
    )
  }

  const moneyField = (name: 'baseSalary' | 'insuranceSalary', label: string, required = false) => {
    const id = `employee-${name}`
    const message = errorOf(name)
    return (
      <Field label={label} htmlFor={id} required={required} error={message}>
        <Controller
          control={control}
          name={name}
          rules={required ? { required: 'Nhập lương cơ bản' } : undefined}
          render={({ field: { value, onChange, onBlur, ref } }) => (
            <MoneyInput
              ref={ref}
              id={id}
              value={value}
              onChange={onChange}
              onBlur={onBlur}
              onInvalidChange={(invalid) => setInvalidField(name, invalid)}
              error={Boolean(message)}
            />
          )}
        />
      </Field>
    )
  }

  return (
    <Dialog
      open={open}
      size='lg'
      icon={isEditing ? 'edit' : 'user-add'}
      title={isEditing ? 'Cập nhật nhân viên' : 'Thêm nhân viên'}
      // Đang lưu thì không cho đóng; form dài nên bấm nhầm ra ngoài không đóng
      onClose={isSaving ? undefined : onCancel}
      closeOnBackdrop={false}
      footer={
        <>
          <Button variant='secondary' onClick={onCancel} disabled={isSaving}>
            Hủy
          </Button>
          <Button variant='primary' type='submit' form={FORM_ID} loading={isSaving} disabled={hasInvalidInput}>
            {isEditing ? 'Lưu thay đổi' : 'Tạo nhân viên'}
          </Button>
        </>
      }
    >
      <form id={FORM_ID} onSubmit={handleSave} noValidate className='flex flex-col gap-4'>
        <SectionTitle>Thông tin cá nhân</SectionTitle>
        <div className='grid gap-4 md:grid-cols-2'>
          {textField('fullName', 'Họ tên', 'Nguyễn Văn A', { required: 'Nhập họ tên' }, { required: true })}
          {dateField('dob', 'Ngày sinh')}
          <Field label='Giới tính' htmlFor='employee-gender'>
            <Select id='employee-gender' placeholder='Chọn giới tính' options={genderOptions} {...register('gender')} />
          </Field>
          {textField(
            'idNumber',
            'Số CMND/CCCD',
            '012345678901',
            { pattern: { value: ID_NUMBER_PATTERN, message: 'CMND/CCCD phải là 9 hoặc 12 số' } },
            { maxLength: 12 }
          )}
          {textField('phone', 'Số điện thoại', '0912345678', {
            pattern: { value: PHONE_PATTERN, message: 'SĐT 10 số bắt đầu bằng 0' }
          })}
          {textField('email', 'Email', 'nhanvien@congty.vn', {
            validate: (value) => !value || isValidEmail(String(value)) || 'Email không hợp lệ'
          })}
          {textField(
            'address',
            'Địa chỉ',
            'Số nhà, đường, phường/xã, quận/huyện, tỉnh/thành phố',
            {},
            { className: 'md:col-span-2' }
          )}
        </div>

        <SectionTitle>Thông tin công việc</SectionTitle>
        <div className='grid gap-4 md:grid-cols-2'>
          {textField('department', 'Phòng ban', 'Kế toán')}
          {textField('position', 'Chức vụ', 'Kế toán viên')}
          {dateField('startDate', 'Ngày bắt đầu', true)}
          {isEditing && dateField('endDate', 'Ngày nghỉ việc')}
          <Field label='Loại hợp đồng' htmlFor='employee-contractType' required>
            <Select
              id='employee-contractType'
              options={contractTypeOptions}
              {...register('contractType', { required: true })}
            />
          </Field>
          {moneyField('baseSalary', 'Lương cơ bản', true)}
          {moneyField('insuranceSalary', 'Lương đóng BHXH')}
          <Field label='Số người phụ thuộc' htmlFor='employee-dependentsCount' error={errorOf('dependentsCount')}>
            <Controller
              control={control}
              name='dependentsCount'
              render={({ field: { value, onChange, onBlur, ref } }) => (
                <NumberInput
                  ref={ref}
                  id='employee-dependentsCount'
                  value={value}
                  min={0}
                  onChange={onChange}
                  onBlur={onBlur}
                  onInvalidChange={(invalid) => setInvalidField('dependentsCount', invalid)}
                  error={Boolean(errorOf('dependentsCount'))}
                />
              )}
            />
          </Field>
        </div>

        <SectionTitle>Bảo hiểm và thuế</SectionTitle>
        <div className='grid gap-4 md:grid-cols-2'>
          {textField('insuranceNo', 'Số sổ BHXH', 'Số sổ bảo hiểm xã hội', {}, { maxLength: 30 })}
          {dateField('insuranceJoinDate', 'Ngày tham gia BHXH')}
          {textField(
            'personalTaxCode',
            'Mã số thuế cá nhân',
            '0123456789',
            { pattern: { value: PERSONAL_TAX_CODE_PATTERN, message: 'Mã số thuế phải là 10 hoặc 13 số' } },
            { maxLength: 13 }
          )}
          {textField('bankAccount', 'Số tài khoản ngân hàng', 'Số tài khoản nhận lương', {}, { maxLength: 50 })}
        </div>

        <SectionTitle>Tài khoản đăng nhập</SectionTitle>
        {employee ? (
          employee.userId ? (
            <Alert tone='success' title={`Đã liên kết tài khoản: ${employee.accountUsername ?? employee.code}`}>
              Tài khoản được quản lý tại màn hình Tài khoản, hoặc dùng nút gỡ liên kết trong danh sách nhân viên.
            </Alert>
          ) : (
            <Alert tone='info' title='Nhân viên chưa có tài khoản đăng nhập'>
              Dùng nút “Liên kết tài khoản” trong danh sách nhân viên để cấp tài khoản và vai trò.
            </Alert>
          )
        ) : (
          <div className='grid gap-4 md:grid-cols-2'>
            <Field hint='Hệ thống gửi tên đăng nhập và mật khẩu tạm thời tới email nhân viên.'>
              <Controller
                control={control}
                name='createAccount'
                render={({ field: { value, onChange } }) => (
                  <Switch
                    label='Tạo tài khoản đăng nhập'
                    checked={value}
                    onChange={(event) => onChange(event.target.checked)}
                  />
                )}
              />
            </Field>
            {createAccount && (
              <Field label='Vai trò tài khoản' required error={errors.roleCodes?.message}>
                <Controller
                  control={control}
                  name='roleCodes'
                  rules={{
                    // Chỉ bắt buộc khi bật tạo tài khoản, như Form.Item cũ chỉ hiện khi bật
                    validate: (value) => !getValues('createAccount') || value.length > 0 || 'Chọn ít nhất một vai trò'
                  }}
                  render={({ field: { value, onChange } }) => (
                    <RoleCheckboxGroup aria-label='Vai trò tài khoản' value={value} onChange={onChange} />
                  )}
                />
              </Field>
            )}
          </div>
        )}

        <EmployeeAttachments
          employee={employee}
          contractFile={contractFile}
          photoFile={photoFile}
          disabled={isSaving}
          onContractFileChange={setContractFile}
          onPhotoFileChange={setPhotoFile}
        />
      </form>
    </Dialog>
  )
}

export default EmployeeFormModal
