import React from 'react';
import { Icon } from '../core/Icon.jsx';
import { IconButton } from '../core/IconButton.jsx';
export function AIPanel({ variant = 'panel', title = 'Trợ lý thuế & kế toán', subtitle = 'Trả lời kèm căn cứ pháp lý', context, actions, onClose, onExpand, composer, disclaimer = 'Trợ lý có thể sai. Kiểm tra nguồn trích dẫn trước khi áp dụng.', children, style }) {
  return (
    <section className={'sb-aipanel' + (variant === 'page' ? ' sb-aipanel--page' : '')} aria-label={title} style={style}>
      {variant === 'panel' && (
        <div className="sb-aipanel__head">
          <span className="sb-aipanel__mark"><Icon name="robot" /></span>
          <div className="sb-aipanel__title">{title}<small>{subtitle}</small></div>
          {actions}
          {onExpand && <IconButton icon="expand" label="Mở trang Trợ lý" size="sm" onClick={onExpand} />}
          {onClose && <IconButton icon="close" label="Đóng" size="sm" tooltip={false} onClick={onClose} />}
        </div>
      )}
      {context && <div className="sb-aipanel__context">{context}</div>}
      <div className="sb-aipanel__log" role="log" aria-live="polite">{children}</div>
      {composer && <div className="sb-aipanel__foot">{composer}{disclaimer && <p className="sb-aipanel__disclaimer">{disclaimer}</p>}</div>}
    </section>
  );
}
