import { useRef, useState, type DragEvent, type ReactNode } from 'react'
import { Icon } from '../core/Icon'
import { IconButton } from '../core/IconButton'

export interface FileUploadProps {
  /** Như thuộc tính accept của <input type=file>: ".xlsx,.csv", "image/*" */
  accept?: string
  multiple?: boolean
  maxSizeMb?: number
  files: File[]
  onChange: (files: File[]) => void
  disabled?: boolean
  hint?: ReactNode
  /** Ẩn danh sách tệp đã chọn (khi nơi dùng tự hiển thị, vd. lưới ảnh) */
  hideList?: boolean
}

/** File có khớp accept không (đuôi tệp, kiểu MIME, hoặc nhóm "image/*") */
function matchesAccept(file: File, accept?: string) {
  if (!accept) return true
  const name = file.name.toLowerCase()
  const type = file.type.toLowerCase()
  return accept
    .split(',')
    .map((a) => a.trim().toLowerCase())
    .filter(Boolean)
    .some((a) =>
      a.startsWith('.') ? name.endsWith(a) : a.endsWith('/*') ? type.startsWith(a.slice(0, -1)) : type === a
    )
}

const formatSize = (bytes: number) =>
  bytes >= 1024 * 1024
    ? (bytes / 1024 / 1024).toLocaleString('vi-VN', { maximumFractionDigits: 1 }) + ' MB'
    : Math.max(1, Math.round(bytes / 1024)).toLocaleString('vi-VN') + ' KB'

export function FileUpload({
  accept,
  multiple = false,
  maxSizeMb,
  files,
  onChange,
  disabled,
  hint,
  hideList = false
}: FileUploadProps) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [errors, setErrors] = useState<string[]>([])
  const [dragging, setDragging] = useState(false)

  const add = (list: FileList | null) => {
    if (!list) return
    const ok: File[] = []
    const bad: string[] = []
    for (const f of Array.from(list)) {
      if (!matchesAccept(f, accept)) bad.push(`${f.name}: không đúng định dạng (${accept})`)
      else if (maxSizeMb !== undefined && f.size > maxSizeMb * 1024 * 1024)
        bad.push(`${f.name}: tệp vượt quá ${maxSizeMb.toLocaleString('vi-VN')} MB`)
      else ok.push(f)
    }
    setErrors(bad)
    if (ok.length) onChange(multiple ? [...files, ...ok] : ok.slice(0, 1))
  }

  const open = () => {
    if (!disabled) inputRef.current?.click()
  }

  const onDrop = (e: DragEvent) => {
    e.preventDefault()
    setDragging(false)
    if (!disabled) add(e.dataTransfer.files)
  }

  return (
    <div className='sb-upload'>
      <div
        role='button'
        tabIndex={disabled ? -1 : 0}
        aria-disabled={disabled || undefined}
        className={['sb-upload__zone', dragging && 'sb-upload__zone--drag'].filter(Boolean).join(' ')}
        onClick={open}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault()
            open()
          }
        }}
        onDragOver={(e) => {
          e.preventDefault()
          if (!disabled) setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
      >
        <Icon name='upload' size={20} />
        <span>
          <strong>Kéo thả tệp vào đây</strong> hoặc bấm để chọn tệp
        </span>
        {hint && <span className='sb-upload__hint'>{hint}</span>}
        <input
          ref={inputRef}
          type='file'
          hidden
          accept={accept}
          multiple={multiple}
          disabled={disabled}
          onChange={(e) => {
            add(e.target.files)
            // Cho phép chọn lại cùng một tệp sau khi bỏ
            e.target.value = ''
          }}
        />
      </div>
      {errors.length > 0 && (
        <div className='sb-upload__errors' role='alert'>
          {errors.map((m) => (
            <span key={m}>
              <Icon name='exclamation-circle' size={12} />
              {m}
            </span>
          ))}
        </div>
      )}
      {!hideList && files.length > 0 && (
        <ul className='sb-upload__list'>
          {files.map((f, i) => (
            <li key={f.name + i} className='sb-upload__file'>
              <Icon name='paper-clip' size={13} />
              <span className='sb-upload__name'>{f.name}</span>
              <span className='sb-upload__size sb-num'>{formatSize(f.size)}</span>
              <IconButton
                icon='delete'
                label={`Bỏ tệp ${f.name}`}
                size='sm'
                tooltip={false}
                disabled={disabled}
                onClick={() => onChange(files.filter((_, j) => j !== i))}
              />
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
