import React from 'react';
import { Icon } from './Icon.jsx';
import { Spinner } from './Spinner.jsx';

export function IconButton({ icon, label, variant = 'ghost', size = 'md', loading = false, tooltip = true, disabled, className = '', ...rest }) {
  const s = size === 'sm' ? 14 : size === 'lg' ? 18 : 16;
  const btn = (
    <button type="button" aria-label={label} className={['sb-btn', 'sb-btn--icon', 'sb-btn--' + variant, size !== 'md' && 'sb-btn--' + size, className].filter(Boolean).join(' ')} disabled={disabled || loading} {...rest}>
      {loading ? <Spinner size={s - 2} /> : <Icon name={icon} size={s} />}
    </button>
  );
  if (!tooltip || !label) return btn;
  return <span className="sb-tooltip">{btn}<span className="sb-tooltip__bubble" role="tooltip">{label}</span></span>;
}
