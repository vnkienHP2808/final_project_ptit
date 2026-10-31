import { useEffect, useState } from 'react'
import { Icon } from '../core/Icon'
import { IconButton } from '../core/IconButton'
import { FileUpload } from './FileUpload'

export interface ExistingImage {
  id: number
  url: string
  name: string
  /** Dung lượng đã định dạng, vd. "120 KB" */
  sizeText?: string
}

export interface ImageUploadGridProps {
  existing: ExistingImage[]
  /** Ảnh có sẵn đã đánh dấu xóa (chỉ xóa thật khi lưu) */
  deletedIds: number[]
  primaryId?: number
  onTogglePrimary: (id: number) => void
  onToggleDelete: (id: number) => void
  newFiles: File[]
  onNewFilesChange: (files: File[]) => void
  maxSizeMb?: number
  disabled?: boolean
}

/** Lưới ảnh sản phẩm: ảnh có sẵn (đặt ảnh chính, xóa/khôi phục) và ảnh mới chọn (xem trước, bỏ) */
export function ImageUploadGrid({
  existing,
  deletedIds,
  primaryId,
  onTogglePrimary,
  onToggleDelete,
  newFiles,
  onNewFilesChange,
  maxSizeMb,
  disabled
}: ImageUploadGridProps) {
  // URL xem trước cho ảnh mới; thu hồi khi danh sách đổi hoặc component gỡ để không rò bộ nhớ
  const [previews, setPreviews] = useState<string[]>([])
  useEffect(() => {
    const urls = newFiles.map((f) => URL.createObjectURL(f))
    setPreviews(urls)
    return () => urls.forEach((u) => URL.revokeObjectURL(u))
  }, [newFiles])

  return (
    <div className='sb-imggrid'>
      {existing.length + newFiles.length > 0 && (
        <ul className='sb-imggrid__list'>
          {existing.map((img) => {
            const deleted = deletedIds.includes(img.id)
            const primary = primaryId === img.id
            return (
              <li
                key={img.id}
                className={[
                  'sb-imggrid__item',
                  deleted && 'sb-imggrid__item--deleted',
                  primary && 'sb-imggrid__item--primary'
                ]
                  .filter(Boolean)
                  .join(' ')}
              >
                <img src={img.url} alt={img.name} />
                {primary && <span className='sb-imggrid__badge'>Ảnh chính</span>}
                <div className='sb-imggrid__meta'>
                  <span className='sb-imggrid__name' title={img.name}>
                    {img.name}
                  </span>
                  {img.sizeText && <span className='sb-imggrid__size sb-num'>{img.sizeText}</span>}
                </div>
                <div className='sb-imggrid__actions'>
                  <IconButton
                    icon='star'
                    size='sm'
                    tooltip={false}
                    label={`Ảnh chính ${img.name}`}
                    aria-pressed={primary}
                    disabled={disabled || deleted}
                    onClick={() => onTogglePrimary(img.id)}
                  />
                  <IconButton
                    icon={deleted ? 'undo' : 'delete'}
                    size='sm'
                    tooltip={false}
                    variant={deleted ? 'ghost' : 'danger-ghost'}
                    label={`${deleted ? 'Khôi phục ảnh' : 'Xóa ảnh'} ${img.name}`}
                    disabled={disabled}
                    onClick={() => onToggleDelete(img.id)}
                  />
                </div>
              </li>
            )
          })}
          {newFiles.map((f, i) => (
            <li key={f.name + i} className='sb-imggrid__item sb-imggrid__item--new'>
              {previews[i] && <img src={previews[i]} alt={f.name} />}
              <span className='sb-imggrid__badge sb-imggrid__badge--new'>Mới</span>
              <div className='sb-imggrid__meta'>
                <span className='sb-imggrid__name' title={f.name}>
                  {f.name}
                </span>
              </div>
              <div className='sb-imggrid__actions'>
                <IconButton
                  icon='close'
                  size='sm'
                  tooltip={false}
                  label={`Bỏ ảnh ${f.name}`}
                  disabled={disabled}
                  onClick={() => onNewFilesChange(newFiles.filter((_, j) => j !== i))}
                />
              </div>
            </li>
          ))}
        </ul>
      )}
      <FileUpload
        accept='image/*'
        multiple
        maxSizeMb={maxSizeMb}
        disabled={disabled}
        // Danh sách ảnh đã chọn do lưới này hiển thị, FileUpload chỉ lo vùng thả tệp
        files={newFiles}
        hideList
        onChange={onNewFilesChange}
        hint={
          <span className='inline-flex items-center gap-1'>
            <Icon name='picture' size={12} />
            Ảnh JPG, PNG{maxSizeMb ? `, tối đa ${maxSizeMb} MB mỗi ảnh` : ''}
          </span>
        }
      />
    </div>
  )
}
