import React from 'react';
import { Icon } from '../core/Icon.jsx';
const TONE_ICON = { success: 'check-circle', warning: 'warning', danger: 'close-circle', info: 'info-circle', neutral: 'info-circle' };
const TONE_COLOR = { success: 'var(--status-success-solid)', warning: 'var(--amber-600)', danger: 'var(--status-danger-solid)', info: 'var(--status-info-solid)', neutral: 'var(--slate-500)' };
export function Alert({ tone = 'info', title, children, actions, icon, onClose }) {
  return (
    <div className={'sb-alert sb-tone-' + tone} role={tone === 'danger' ? 'alert' : 'status'}>
      <span className="sb-alert__icon" style={{ color: TONE_COLOR[tone] }}><Icon name={icon || TONE_ICON[tone]} /></span>
      <div className="sb-alert__body">
        {title && <strong className="sb-alert__title" style={{ color: 'var(--text-strong)' }}>{title}</strong>}
        {children && <div className="sb-alert__desc">{children}</div>}
        {actions && <div className="sb-alert__actions">{actions}</div>}
      </div>
      {onClose && <button type="button" onClick={onClose} aria-label="Đóng" style={{ border: 0, background: 'none', cursor: 'pointer', color: 'var(--text-muted)', padding: 2, height: 20, display: 'inline-flex' }}><Icon name="close" size={12} /></button>}
    </div>
  );
}
