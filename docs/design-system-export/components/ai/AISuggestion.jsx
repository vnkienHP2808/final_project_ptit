import React from 'react';
import { Icon } from '../core/Icon.jsx';
export function AISuggestion({ label = 'Gợi ý từ trợ lý', children, actions, unsavedLabel = 'Chưa lưu vào hệ thống' }) {
  return (
    <div className="sb-aisug">
      <div className="sb-aisug__head"><span className="sb-aisug__label"><Icon name="bulb" size={13} />{label}</span>{unsavedLabel && <span className="sb-aisug__unsaved"><Icon name="info-circle" size={11} />{unsavedLabel}</span>}</div>
      <div className="sb-aisug__body">{children}</div>
      {actions && <div className="sb-aisug__actions">{actions}</div>}
    </div>
  );
}
