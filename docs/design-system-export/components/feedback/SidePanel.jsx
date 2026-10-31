import React from 'react';
import { IconButton } from '../core/IconButton.jsx';
export function SidePanel({ open = true, eyebrow, title, actions, footer, onClose, width, inline = false, overlay = false, children }) {
  if (!open) return null;
  const panel = (
    <aside className={'sb-sidepanel' + (inline ? ' sb-sidepanel--inline' : '')} style={{ width, zIndex: overlay ? 'var(--z-dialog)' : undefined }} role="dialog" aria-label={typeof title === 'string' ? title : undefined}>
      <div className="sb-sidepanel__head">
        <div style={{ flex: 1, minWidth: 0 }}>
          {eyebrow && <div className="sb-sidepanel__eyebrow">{eyebrow}</div>}
          <h2 className="sb-sidepanel__title">{title}</h2>
        </div>
        {actions}
        {onClose && <IconButton icon="close" label="Đóng" size="sm" tooltip={false} onClick={onClose} />}
      </div>
      <div className="sb-sidepanel__body">{children}</div>
      {footer && <div className="sb-sidepanel__foot">{footer}</div>}
    </aside>
  );
  if (!overlay) return panel;
  return <><div className="sb-overlay" style={{ background: 'rgba(15,23,42,.25)' }} onClick={onClose} />{panel}</>;
}
