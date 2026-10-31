import React from 'react';
import { Button } from '../core/Button.jsx';
import { Tag } from '../core/Tag.jsx';
export function FilterBar({ children, actions, chips = [], onReset, resultLabel }) {
  return (
    <div className="sb-filterbar">
      <div className="sb-filterbar__fields">{children}</div>
      <div className="sb-filterbar__actions">
        {resultLabel && <span style={{ fontSize: 'var(--text-xs)', color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>{resultLabel}</span>}
        {onReset && <Button variant="ghost" size="sm" icon="undo" onClick={onReset} disabled={!chips.length}>Xóa lọc</Button>}
        {actions}
      </div>
      {chips.length > 0 && (
        <div className="sb-filterbar__chips">Đang lọc:{chips.map((c) => <Tag key={c.key} onRemove={c.onRemove}>{c.label}</Tag>)}</div>
      )}
    </div>
  );
}
