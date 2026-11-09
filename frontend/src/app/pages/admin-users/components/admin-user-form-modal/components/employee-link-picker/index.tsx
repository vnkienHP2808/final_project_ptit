import { useEffect, useMemo, useState } from 'react'
import { Controller, type Control, type UseFormSetValue } from 'react-hook-form'
import { Button, Combobox, Field, Icon } from '@/shared/design-system'
import adminUserService from '@/shared/services/admin-user.service'
import { getErrorMessage } from '@/shared/utils/error.util'
import type { EmployeeLinkOption } from '@/shared/types/admin-user.type'
import type { AdminUserFormValues } from '../../admin-user-form.type'
import { FormSection } from '../form-layout'

interface EmployeeLinkPickerProps {
  control: Control<AdminUserFormValues>
  setValue: UseFormSetValue<AdminUserFormValues>
  open: boolean
  isEditing: boolean
  targetUserId?: number
  onSelectEmployee: (employee: EmployeeLinkOption | null) => void
  error?: string
}

interface EmployeeOption {
  value: number
  label: string
  employee: EmployeeLinkOption
}

const EmployeeLinkPicker = ({
  control,
  setValue,
  open,
  isEditing,
  targetUserId,
  onSelectEmployee,
  error
}: EmployeeLinkPickerProps) => {
  const [employees, setEmployees] = useState<EmployeeLinkOption[]>([])
  const [loading, setLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)

  useEffect(() => {
    if (!open) return

    let cancelled = false
    setLoading(true)
    setLoadError(null)
    adminUserService
      .getLinkableEmployees()
      .then((response) => {
        if (cancelled) return
        const list = response.data.data ?? []
        setEmployees(list)
        if (isEditing && targetUserId != null) {
          const linked = list.find((employee) => employee.userId === targetUserId)
          if (linked) setValue('employeeId', linked.id)
        }
      })
      .catch((error) => {
        if (!cancelled) setLoadError(getErrorMessage(error))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [open, isEditing, targetUserId, setValue])

  const options = useMemo<EmployeeOption[]>(
    () =>
      employees
        .filter((employee) => !employee.userId || (isEditing && employee.userId === targetUserId))
        .map((employee) => ({
          value: employee.id,
          label: `${employee.code} · ${employee.fullName}${employee.email ? ` · ${employee.email}` : ''}`,
          employee
        })),
    [employees, isEditing, targetUserId]
  )

  const fieldError = error ?? loadError ?? undefined

  return (
    <FormSection
      icon={<Icon name='link' size={16} />}
      title='Liên kết hồ sơ nhân viên'
      description='Gắn tài khoản này với hồ sơ nhân sự để đồng bộ họ tên, email và chấm công.'
    >
      <Field
        label='Hồ sơ nhân viên'
        error={fieldError}
        hint={
          isEditing
            ? 'Có thể gắn tài khoản với một hồ sơ chưa có tài khoản. Email tài khoản phải trùng email hồ sơ.'
            : 'Chỉ hiển thị nhân viên chưa có tài khoản. Chọn hồ sơ để tự điền họ tên và email.'
        }
      >
        <Controller
          control={control}
          name='employeeId'
          render={({ field }) => (
            <div className='flex min-w-0 items-center gap-2'>
              <div className='min-w-0 flex-1'>
                <Combobox<EmployeeOption>
                  aria-label='Hồ sơ nhân viên'
                  value={options.find((option) => option.value === field.value) ?? null}
                  options={options}
                  getKey={(option) => option.value}
                  getLabel={(option) => option.label}
                  loading={loading}
                  placeholder='Chọn hồ sơ nhân viên (không bắt buộc)'
                  error={Boolean(fieldError)}
                  onChange={(option) => {
                    field.onChange(option?.value ?? null)
                    setValue('unlinkEmployee', isEditing && !option, { shouldDirty: true })
                    onSelectEmployee(option?.employee ?? null)
                  }}
                />
              </div>
              {field.value != null && (
                <Button
                  size='sm'
                  variant='link'
                  onClick={() => {
                    field.onChange(null)
                    setValue('unlinkEmployee', isEditing, { shouldDirty: true })
                    onSelectEmployee(null)
                  }}
                >
                  Bỏ chọn
                </Button>
              )}
            </div>
          )}
        />
      </Field>
    </FormSection>
  )
}

export default EmployeeLinkPicker
