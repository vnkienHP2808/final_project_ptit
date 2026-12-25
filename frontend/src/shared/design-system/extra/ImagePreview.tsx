import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { IconButton } from '../core/IconButton'
import { Thumb } from '../data/Thumb'
import { useLayer } from '../internal/useLayer'

export interface PreviewImage {
  src: string
  alt?: string
}

export interface ImagePreviewProps {
  images: PreviewImage[]
  /** Cạnh ảnh nhỏ (px) */
  size?: number
  className?: string
  /** Ẩn số ảnh còn lại khi thumbnail đã nằm trong danh sách hiển thị đủ ảnh. */
  showCount?: boolean
}

/** Ảnh nhỏ bấm để xem lớn; nhiều ảnh thì chuyển bằng ← →; Esc hoặc bấm nền để đóng */
export function ImagePreview({ images, size = 96, className = '', showCount = true }: ImagePreviewProps) {
  const [index, setIndex] = useState<number | null>(null)
  const [broken, setBroken] = useState(false)
  const open = index !== null
  const close = () => setIndex(null)
  useLayer(open, close)

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'ArrowRight') setIndex((i) => (i === null ? i : (i + 1) % images.length))
      if (e.key === 'ArrowLeft') setIndex((i) => (i === null ? i : (i - 1 + images.length) % images.length))
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [open, images.length])

  const first = images[0]
  if (!first || broken) return <Thumb size={size} />

  const current = index !== null ? images[index] : null
  return (
    <>
      <button
        type='button'
        className={'sb-imgprev ' + className}
        style={{ width: size, height: size }}
        aria-label='Xem ảnh lớn'
        onClick={() => setIndex(0)}
      >
        <img src={first.src} alt={first.alt ?? ''} onError={() => setBroken(true)} />
        {showCount && images.length > 1 && <span className='sb-imgprev__count'>+{images.length - 1}</span>}
      </button>
      {current &&
        createPortal(
          <div
            className='sb-lightbox'
            role='dialog'
            aria-modal='true'
            aria-label='Xem ảnh'
            onMouseDown={(e) => e.target === e.currentTarget && close()}
          >
            <img className='sb-lightbox__img' src={current.src} alt={current.alt ?? ''} />
            <div className='sb-lightbox__bar'>
              {images.length > 1 && (
                <IconButton
                  icon='left'
                  label='Ảnh trước'
                  tooltip={false}
                  onClick={() => setIndex((i) => ((i ?? 0) - 1 + images.length) % images.length)}
                />
              )}
              <span className='sb-num'>
                {(index ?? 0) + 1}/{images.length}
              </span>
              {images.length > 1 && (
                <IconButton
                  icon='right'
                  label='Ảnh sau'
                  tooltip={false}
                  onClick={() => setIndex((i) => ((i ?? 0) + 1) % images.length)}
                />
              )}
              <IconButton icon='close' label='Đóng' tooltip={false} onClick={close} />
            </div>
          </div>,
          document.body
        )}
    </>
  )
}
