import { Controller, type Control } from 'react-hook-form'
import { Checkbox, Icon, Tag } from '@/shared/design-system'
import { ROLE_LABELS } from '@/shared/constants/role.constant'
import type { RoleCode } from '@/shared/types/auth.type'
import { PRIVILEGED_ROLES, ROLE_DESCRIPTIONS, ROLE_TONES } from '../../../../admin-user.constant'
import type { AdminUserFormValues } from '../../admin-user-form.type'
import { FormSection } from '../form-layout'

interface RolePickerProps {
  control: Control<AdminUserFormValues>
  availableRoles: RoleCode[]
  actorIsPrivileged: boolean
  error?: string
}

// Bật/tắt một vai trò; kết quả xếp theo thứ tự availableRoles và bỏ vai trò không có trong danh sách,
// giống Checkbox.Group của Ant Design trước đây
const toggleRole = (selected: RoleCode[], availableRoles: RoleCode[], role: RoleCode, checked: boolean) =>
  availableRoles.filter((item) => (item === role ? checked : selected.includes(item)))

const RolePicker = ({ control, availableRoles, actorIsPrivileged, error }: RolePickerProps) => (
  <FormSection
    icon={<Icon name='safety-certificate' size={16} />}
    title='Vai trò & quyền truy cập'
    description={
      actorIsPrivileged
        ? 'Chọn một hoặc nhiều vai trò phù hợp với công việc của người dùng.'
        : 'Vai trò Nhân sự chỉ được gán các vai trò nghiệp vụ, không gán quyền quản trị.'
    }
  >
    <Controller
      control={control}
      name='roles'
      rules={{
        validate: (value) => (value?.length ?? 0) > 0 || 'Vui lòng chọn ít nhất một vai trò'
      }}
      render={({ field }) => {
        const selected = field.value ?? []
        return (
          <div role='group' aria-label='Vai trò' className='grid grid-cols-1 gap-2 sm:grid-cols-2'>
            {availableRoles.map((role) => {
              const isChecked = selected.includes(role)
              return (
                <div
                  key={role}
                  className={`rounded-control border px-3 py-2.5 transition-colors ${
                    isChecked
                      ? 'border-status-info-border bg-surface-selected'
                      : 'border-border-subtle hover:bg-surface-hover'
                  }`}
                >
                  <Checkbox
                    name={field.name}
                    value={role}
                    checked={isChecked}
                    onChange={(event) =>
                      field.onChange(toggleRole(selected, availableRoles, role, event.target.checked))
                    }
                    onBlur={field.onBlur}
                    label={
                      <span className='inline-flex flex-wrap items-center gap-1.5'>
                        <Tag tone={ROLE_TONES[role]}>{ROLE_LABELS[role]}</Tag>
                        {PRIVILEGED_ROLES.includes(role) && (
                          <span className='text-status-warning-fg text-[10px] font-semibold tracking-wide uppercase'>
                            Quản trị
                          </span>
                        )}
                      </span>
                    }
                    description={ROLE_DESCRIPTIONS[role]}
                  />
                </div>
              )
            })}
          </div>
        )
      }}
    />
    {error && (
      <div className='text-status-danger-fg mt-1.5 flex items-center gap-1 text-xs' role='alert'>
        <Icon name='exclamation-circle' size={12} />
        {error}
      </div>
    )}
  </FormSection>
)

export default RolePicker
