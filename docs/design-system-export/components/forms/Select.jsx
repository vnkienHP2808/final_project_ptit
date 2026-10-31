import React from 'react';
import { Icon } from '../core/Icon.jsx';
export function Select({ options = [], placeholder, size = 'md', error, disabled, icon, className = '', style, ...rest }) {
  const cls = ['sb-input', 'sb-select', size !== 'md' && 'sb-input--' + size, error && 'sb-input--error', disabled && 'sb-input--disabled', className].filter(Boolean).join(' ');
  return (
    <div className={cls} style={style}>
      {icon && <Icon name={icon} size={14} style={{ color: 'var(--slate-400)' }} />}
      <select className="sb-input__control" disabled={disabled} {...rest}>
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {options.map((o) => typeof o === 'string' ? <option key={o} value={o}>{o}</option> : <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
      <Icon name="down" size={11} className="sb-select__chev" />
    </div>
  );
}
