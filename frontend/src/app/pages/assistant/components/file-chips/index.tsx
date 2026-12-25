import { Icon } from '@/shared/design-system'
import type { FileChip } from '../../hooks/use-chat-files'

interface FileChipsProps {
  chips: FileChip[]
  /** Đang chờ trả lời: không gỡ, không nhập (spec §5) */
  disabled: boolean
  /** Có thì hiện "Nhập thành sản phẩm" dưới chip còn file gốc */
  onImport?: (file: File) => void
  onRemove: (key: string) => void
}

const label = (chip: FileChip) =>
  chip.status === 'reading' ? `Đang đọc ${chip.name}…` : chip.pages ? `${chip.name} · ${chip.pages} trang` : chip.name

/** File đính kèm để hỏi, trong thanh ngữ cảnh (spec AI 2026-11-30-chat-file-attachments §5) */
const FileChips = ({ chips, disabled, onImport, onRemove }: FileChipsProps) => (
  <>
    {chips.map((chip) => (
      <span key={chip.key} className={'sb-filechip' + (chip.status === 'error' ? ' sb-filechip--error' : '')}>
        <span className='sb-filechip__name' title={chip.error ?? chip.name}>
          <Icon name='paper-clip' size={12} />
          <span>{label(chip)}</span>
          {chip.status !== 'reading' && (
            <button type='button' aria-label={`Gỡ ${chip.name}`} disabled={disabled} onClick={() => onRemove(chip.key)}>
              <Icon name='close' size={9} />
            </button>
          )}
        </span>
        {chip.status === 'error' && <span className='sb-filechip__error'>{chip.error}</span>}
        {chip.status === 'ready' && chip.file && onImport && (
          <button
            type='button'
            className='sb-filechip__import'
            disabled={disabled}
            onClick={() => chip.file && onImport(chip.file)}
          >
            Nhập thành sản phẩm
          </button>
        )}
      </span>
    ))}
  </>
)

export default FileChips
