import { Input, type InputProps } from '../forms/Input'

export interface SearchInputProps extends Omit<InputProps, 'value' | 'onChange' | 'icon' | 'clearable' | 'onClear'> {
  value: string
  onChange: (value: string) => void
  /** Gọi khi nhấn Enter */
  onSearch?: (value: string) => void
}

export function SearchInput({
  value,
  onChange,
  onSearch,
  placeholder = 'Tìm kiếm',
  onKeyDown,
  ...rest
}: SearchInputProps) {
  return (
    <Input
      {...rest}
      type='search'
      icon='search'
      value={value}
      placeholder={placeholder}
      clearable
      onClear={() => {
        onChange('')
        onSearch?.('')
      }}
      onChange={(e) => onChange(e.target.value)}
      onKeyDown={(e) => {
        if (e.key === 'Enter') onSearch?.(value)
        onKeyDown?.(e)
      }}
    />
  )
}
