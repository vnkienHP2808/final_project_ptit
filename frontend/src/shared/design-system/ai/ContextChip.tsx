import type { ReactNode } from 'react'
import { Icon } from '../core/Icon'
import type { IconName } from '../core/icon-map'

export type ContextChipKind = 'product' | 'business' | 'period' | 'invoice' | 'supplier' | 'general'

const KIND: Record<ContextChipKind, [IconName, string]> = {
  product: ['shopping', 'Đang hỏi về sản phẩm'],
  business: ['shop', 'Hồ sơ doanh nghiệp'],
  period: ['calendar', 'Kỳ áp dụng'],
  invoice: ['file-text', 'Hóa đơn'],
  supplier: ['contacts', 'Nhà cung cấp'],
  general: ['global', 'Câu hỏi chung']
}

/** Shows exactly which product, business profile or period the assistant is reasoning about. */
export interface ContextChipProps {
  kind?: ContextChipKind
  /** Overrides default eyebrow ("Đang hỏi về sản phẩm") */
  eyebrow?: ReactNode
  title: ReactNode
  /** SKU · VAT · category, or business type · tax method */
  meta?: ReactNode
  imageSrc?: string
  /** Pill form for message metadata and history rows */
  compact?: boolean
  onRemove?: () => void
  onChange?: () => void
  /** Chữ của nút onChange (mặc định "Đổi") */
  changeLabel?: string
}

export function ContextChip({
  kind = 'product',
  eyebrow,
  title,
  meta,
  imageSrc,
  compact = false,
  onRemove,
  onChange,
  changeLabel = 'Đổi'
}: ContextChipProps) {
  const k = KIND[kind] || KIND.general
  return (
    <div className={'sb-ctx' + (compact ? ' sb-ctx--compact' : '')}>
      <span className='sb-ctx__icon'>
        {imageSrc ? (
          <img src={imageSrc} alt='' style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
        ) : (
          <Icon name={k[0]} />
        )}
      </span>
      {compact ? (
        <span className='sb-ctx__title' style={{ fontSize: 'var(--text-xs)' }}>
          {title}
        </span>
      ) : (
        <span className='sb-ctx__body'>
          <span className='sb-ctx__eyebrow'>{eyebrow || k[1]}</span>
          <span className='sb-ctx__title'>{title}</span>
          {meta && <span className='sb-ctx__meta'>{meta}</span>}
        </span>
      )}
      {onChange && (
        <button
          type='button'
          onClick={onChange}
          style={{
            border: 0,
            background: 'none',
            color: 'var(--ai-accent)',
            font: '500 12px/1 var(--font-sans)',
            cursor: 'pointer',
            padding: 4
          }}
        >
          {changeLabel}
        </button>
      )}
      {onRemove && (
        <button
          type='button'
          onClick={onRemove}
          aria-label='Bỏ ngữ cảnh'
          style={{
            border: 0,
            background: 'none',
            color: 'var(--text-muted)',
            cursor: 'pointer',
            padding: 4,
            display: 'inline-flex'
          }}
        >
          <Icon name='close' size={compact ? 9 : 11} />
        </button>
      )}
    </div>
  )
}
