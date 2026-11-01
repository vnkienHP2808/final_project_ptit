import type { SelectHTMLAttributes } from 'react'
import { Icon } from '@/shared/design-system'

interface GroupedSelectOption<T extends string> {
  value: T
  label: string
}

interface GroupedSelectGroup<T extends string> {
  label: string
  options: GroupedSelectOption<T>[]
}

interface GroupedSelectProps<T extends string>
  extends Omit<SelectHTMLAttributes<HTMLSelectElement>, 'size' | 'value' | 'onChange'> {
  value: T
  groups: GroupedSelectGroup<T>[]
  onChange: (value: T) => void
  size?: 'sm' | 'md'
}

// Select của design system chưa có nhóm lựa chọn (optgroup): dựng thẻ select gốc với cùng class sb-input/sb-select
const GroupedSelect = <T extends string>({
  value,
  groups,
  onChange,
  size = 'md',
  className = '',
  ...rest
}: GroupedSelectProps<T>) => {
  const values = groups.flatMap((group) => group.options.map((option) => option.value))
  return (
    <div className={['sb-input', 'sb-select', size === 'sm' && 'sb-input--sm', className].filter(Boolean).join(' ')}>
      <select
        className='sb-input__control'
        value={value}
        onChange={(event) => {
          const next = values.find((item) => item === event.target.value)
          if (next) onChange(next)
        }}
        {...rest}
      >
        {groups.map((group) => (
          <optgroup key={group.label} label={group.label}>
            {group.options.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
      <Icon name='down' size={11} className='sb-select__chev' />
    </div>
  )
}

export type { GroupedSelectGroup, GroupedSelectOption, GroupedSelectProps }
export default GroupedSelect
