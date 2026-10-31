import React from 'react';
import { Icon } from '../core/Icon.jsx';
export function SegmentedControl({ options = [], value, onChange, ariaLabel }) {
  return (
    <div className="sb-seg" role="group" aria-label={ariaLabel}>
      {options.map((o) => (
        <button key={o.value} type="button" className="sb-seg__item" aria-pressed={value === o.value} onClick={() => onChange && onChange(o.value)}>
          {o.icon && <Icon name={o.icon} size={13} />}{o.label}{o.count !== undefined && <span className="sb-seg__count">{o.count}</span>}
        </button>
      ))}
    </div>
  );
}
