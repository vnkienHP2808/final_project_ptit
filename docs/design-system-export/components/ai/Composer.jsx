import React from 'react';
import { Icon } from '../core/Icon.jsx';
export function Composer({ value, onChange, onSubmit, placeholder = 'Hỏi về thuế, kế toán; có thể nhập tên hoặc SKU sản phẩm…', disabled = false, busy = false, hint = 'Enter để gửi · Shift + Enter xuống dòng', tools }) {
  const [inner, setInner] = React.useState('');
  const v = value !== undefined ? value : inner;
  const set = (x) => (onChange ? onChange(x) : setInner(x));
  const send = () => { if (!v.trim() || busy || disabled) return; onSubmit && onSubmit(v.trim()); if (value === undefined) setInner(''); };
  return (
    <form className="sb-composer" onSubmit={(e) => { e.preventDefault(); send(); }}>
      <textarea rows={2} value={v} placeholder={placeholder} disabled={disabled} aria-label="Câu hỏi" onChange={(e) => set(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); } }} />
      <div className="sb-composer__bar">
        <span className="sb-composer__hint">{tools}{hint}</span>
        <button type="submit" className="sb-composer__send" disabled={!v.trim() || busy || disabled} aria-label="Gửi câu hỏi">{busy ? <span className="sb-spinner" style={{ width: 14, height: 14 }} /> : <Icon name="send" size={15} />}</button>
      </div>
    </form>
  );
}
export function TypingIndicator({ label = 'Đang tra cứu văn bản…' }) {
  return <div className="sb-typing" role="status"><i /><i /><i /><span>{label}</span></div>;
}
export function StarterPrompts({ items = [], onPick }) {
  return <div className="sb-starters">{items.map((s, i) => <button key={i} type="button" className="sb-starter" onClick={() => onPick && onPick(s)}><span className="sb-starter__icon"><Icon name={s.icon || 'message'} size={14} /></span><span><strong>{s.title}</strong>{s.hint && <small>{s.hint}</small>}</span></button>)}</div>;
}
