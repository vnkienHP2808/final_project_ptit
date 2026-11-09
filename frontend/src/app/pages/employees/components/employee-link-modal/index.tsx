import { useEffect } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { Alert, Button, Dialog, Field } from '@/shared/design-system'
import type { RoleCode } from '@/shared/types/auth.type'
import type { Employee } from '@/shared/types/employee.type'
import { inferRoleCodes } from '../../employee.util'
import RoleCheckboxGroup from '../role-checkbox-group'

interface EmployeeLinkModalProps {
  employee: Employee | null
  isLinking: boolean
  onCancel: () => void
  onSubmit: (roleCodes: RoleCode[]) => void
}

interface LinkFormValues {
  roleCodes: RoleCode[]
}

const FORM_ID = 'employee-link-form'

const EmployeeLinkModal = ({ employee, isLinking, onCancel, onSubmit }: EmployeeLinkModalProps) => {
  const {
    control,
    handleSubmit,
    reset,
    formState: { errors }
  } = useForm<LinkFormValues>({ defaultValues: { roleCodes: [] } })

  // Mở cho nhân viên nào thì đoán sẵn vai trò theo phòng ban / chức vụ của người đó
  useEffect(() => {
    reset({ roleCodes: employee ? inferRoleCodes(employee) : [] })
  }, [employee, reset])

  const handleSave = handleSubmit((values) => onSubmit(values.roleCodes))

  return (
    <Dialog
      open={Boolean(employee)}
      size='md'
      icon='link'
      title='Liên kết tài khoản hệ thống'
      onClose={isLinking ? undefined : onCancel}
      footer={
        <>
          <Button variant='secondary' onClick={onCancel} disabled={isLinking}>
            Hủy
          </Button>
          <Button variant='primary' type='submit' form={FORM_ID} loading={isLinking}>
            Liên kết tài khoản
          </Button>
        </>
      }
    >
      {employee && (
        <div className='flex flex-col gap-4'>
          <Alert tone='info' title={`Tên đăng nhập: ${employee.code}`}>
            {`Mật khẩu tạm thời sẽ được gửi tới ${employee.email}. Nếu email này từng có tài khoản đã gỡ liên kết, hệ thống dùng lại tài khoản cũ và cấp mật khẩu mới. Nhân viên nên đổi mật khẩu sau lần đăng nhập đầu tiên.`}
          </Alert>
          <div className='rounded-card border-border-subtle bg-surface-subtle border px-4 py-3'>
            <div className='text-text-strong text-sm font-semibold'>{employee.fullName}</div>
            <div className='text-text-secondary mt-1 text-xs'>
              {employee.code} · {employee.department ?? 'Chưa có phòng ban'}
            </div>
          </div>
          <form id={FORM_ID} onSubmit={handleSave} noValidate>
            <Field
              label='Vai trò tài khoản'
              required
              error={errors.roleCodes?.message}
              hint='Vai trò quyết định các chức năng nhân viên được truy cập sau khi đăng nhập.'
            >
              <Controller
                control={control}
                name='roleCodes'
                rules={{ validate: (value) => value.length > 0 || 'Chọn ít nhất một vai trò' }}
                render={({ field: { value, onChange } }) => (
                  <RoleCheckboxGroup
                    aria-label='Vai trò tài khoản'
                    value={value}
                    onChange={onChange}
                    disabled={isLinking}
                  />
                )}
              />
            </Field>
          </form>
        </div>
      )}
    </Dialog>
  )
}

export default EmployeeLinkModal
