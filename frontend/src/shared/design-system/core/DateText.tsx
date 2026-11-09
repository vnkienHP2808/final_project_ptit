import type { CSSProperties } from 'react'
import { formatDateText, type DateTextMode } from './format'

/** Vietnamese date display: DD/MM/YYYY, DD/MM/YYYY HH:mm */
export interface DateTextProps {
  value: string | Date | null | undefined
  mode?: DateTextMode
  className?: string
  style?: CSSProperties
}

export function DateText({ value, mode = 'date', className = '', style }: DateTextProps) {
  const d = value ? new Date(value) : null
  // Ngày sai định dạng: toISOString sẽ ném lỗi, nên chỉ bỏ thuộc tính dateTime
  const iso = d && !Number.isNaN(d.getTime()) ? d.toISOString() : undefined
  return (
    <time
      className={'sb-num ' + className}
      dateTime={iso}
      title={formatDateText(value, 'datetime')}
      style={{ whiteSpace: 'nowrap', ...style }}
    >
      {formatDateText(value, mode)}
    </time>
  )
}
