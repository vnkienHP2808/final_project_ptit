import { Checkbox } from '@/shared/design-system'
import type { RoleCode } from '@/shared/types/auth.type'
import { linkRoleOptions } from '../../employee.util'

interface RoleCheckboxGroupProps {
  value: RoleCode[]
  onChange: (value: RoleCode[]) => void
  'aria-label'?: string
  disabled?: boolean
}

// Thay Select mode='multiple' cũ: chỉ bốn vai trò nên dùng nhóm Checkbox, thứ tự mảng gửi đi theo thứ tự bấm chọn
const RoleCheckboxGroup = ({ value, onChange, disabled, 'aria-label': ariaLabel }: RoleCheckboxGroupProps) => (
  <div role='group' aria-label={ariaLabel} className='grid gap-2 sm:grid-cols-2'>
    {linkRoleOptions.map((option) => {
      const checked = value.includes(option.value)
      return (
        <Checkbox
          key={option.value}
          label={option.label}
          checked={checked}
          disabled={disabled}
          onChange={() => onChange(checked ? value.filter((role) => role !== option.value) : [...value, option.value])}
        />
      )
    })}
  </div>
)

export default RoleCheckboxGroup
