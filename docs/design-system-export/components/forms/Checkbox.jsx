import React from 'react';
import { Icon } from '../core/Icon.jsx';
export function Checkbox({ label, description, checked, indeterminate, disabled, onChange, ...rest }) {
  return (
    <label className={'sb-check' + (disabled ? ' sb-check--disabled' : '')}>
      <input type="checkbox" checked={!!checked} disabled={disabled} onChange={onChange} {...rest} />
      <span className="sb-check__box">{indeterminate ? <span style={{ width: 8, height: 2, background: '#fff', borderRadius: 1 }} /> : checked ? <Icon name="check" size={11} /> : null}</span>
      {(label || description) && <span>{label}{description && <span className="sb-check__desc">{description}</span>}</span>}
    </label>
  );
}
