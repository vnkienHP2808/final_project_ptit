import React from 'react';
import { Icon } from '../core/Icon.jsx';
export function LimitationNote({ kind = 'caveat', title, items, children }) {
  const icon = kind === 'expert' ? 'safety' : kind === 'scope' ? 'stop' : 'info-circle';
  const defTitle = kind === 'expert' ? 'Cần chuyên gia kiểm tra trước khi sử dụng kết luận.' : kind === 'scope' ? 'Ngoài phạm vi thuế và kế toán.' : 'Lưu ý kèm câu trả lời';
  return (
    <div className={'sb-limit' + (kind !== 'caveat' ? ' sb-limit--' + kind : '')}>
      <span className="sb-limit__icon"><Icon name={icon} /></span>
      <div><strong style={{ fontWeight: 600 }}>{title || defTitle}</strong>{children && <div>{children}</div>}{items && <ul>{items.map((t, i) => <li key={i}>{t}</li>)}</ul>}</div>
    </div>
  );
}
