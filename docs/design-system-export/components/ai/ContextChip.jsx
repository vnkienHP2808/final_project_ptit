import React from 'react';
import { Icon } from '../core/Icon.jsx';
const KIND = { product: ['shopping', 'Đang hỏi về sản phẩm'], business: ['shop', 'Hồ sơ doanh nghiệp'], period: ['calendar', 'Kỳ áp dụng'], invoice: ['file-text', 'Hóa đơn'], supplier: ['contacts', 'Nhà cung cấp'], general: ['global', 'Câu hỏi chung'] };
export function ContextChip({ kind = 'product', eyebrow, title, meta, imageSrc, compact = false, onRemove, onChange }) {
  const k = KIND[kind] || KIND.general;
  return (
    <div className={'sb-ctx' + (compact ? ' sb-ctx--compact' : '')}>
      <span className="sb-ctx__icon">{imageSrc ? <img src={imageSrc} alt="" style={{ width: '100%', height: '100%', objectFit: 'cover' }} /> : <Icon name={k[0]} />}</span>
      {compact ? <span className="sb-ctx__title" style={{ fontSize: 'var(--text-xs)' }}>{title}</span> : (
        <span className="sb-ctx__body"><span className="sb-ctx__eyebrow">{eyebrow || k[1]}</span><span className="sb-ctx__title">{title}</span>{meta && <span className="sb-ctx__meta">{meta}</span>}</span>
      )}
      {onChange && <button type="button" onClick={onChange} style={{ border: 0, background: 'none', color: 'var(--ai-accent)', font: '500 12px/1 var(--font-sans)', cursor: 'pointer', padding: 4 }}>Đổi</button>}
      {onRemove && <button type="button" onClick={onRemove} aria-label="Bỏ ngữ cảnh" style={{ border: 0, background: 'none', color: 'var(--text-muted)', cursor: 'pointer', padding: 4, display: 'inline-flex' }}><Icon name="close" size={compact ? 9 : 11} /></button>}
    </div>
  );
}
