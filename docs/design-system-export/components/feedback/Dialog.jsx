import React from 'react';
import { Icon } from '../core/Icon.jsx';
import { IconButton } from '../core/IconButton.jsx';
export function Dialog({ open = true, title, description, icon, tone, size = 'md', footer, onClose, inline = false, children }) {
  if (!open) return null;
  const toneBg = tone === 'danger' ? 'var(--red-50)' : tone === 'warning' ? 'var(--amber-50)' : 'var(--blue-50)';
  const toneFg = tone === 'danger' ? 'var(--red-600)' : tone === 'warning' ? 'var(--amber-600)' : 'var(--blue-600)';
  return (
    <div className={'sb-overlay' + (inline ? ' sb-overlay--inline' : '')} onMouseDown={(e) => e.target === e.currentTarget && onClose && onClose()}>
      <div className={'sb-dialog' + (size !== 'md' ? ' sb-dialog--' + size : '')} role="dialog" aria-modal="true" aria-label={typeof title === 'string' ? title : undefined}>
        <div className="sb-dialog__head">
          {icon && <span className="sb-dialog__icon" style={{ background: toneBg, color: toneFg }}><Icon name={icon} /></span>}
          <div style={{ flex: 1, minWidth: 0 }}>
            <h2 className="sb-dialog__title">{title}</h2>
            {description && <p className="sb-dialog__desc">{description}</p>}
          </div>
          {onClose && <IconButton icon="close" label="Đóng" size="sm" tooltip={false} onClick={onClose} />}
        </div>
        {children && <div className="sb-dialog__body">{children}</div>}
        {footer && <div className="sb-dialog__foot">{footer}</div>}
      </div>
    </div>
  );
}
