import React from 'react';
import { Icon } from '../core/Icon.jsx';
export function Tabs({ tabs = [], value, onChange, style }) {
  return (
    <div className="sb-tabs" role="tablist" style={style}>
      {tabs.map((t) => (
        <button key={t.value} type="button" role="tab" className="sb-tabs__tab" aria-selected={value === t.value} onClick={() => onChange && onChange(t.value)}>
          {t.icon && <Icon name={t.icon} size={14} />}{t.label}{t.count !== undefined && <span className="sb-tabs__count">{t.count}</span>}
        </button>
      ))}
    </div>
  );
}
