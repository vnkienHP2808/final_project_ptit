import React from 'react';
import { Icon } from './Icon.jsx';

export function Tag({ tone, icon, onRemove, children, className = '', ...rest }) {
  return (
    <span className={['sb-tag', tone && 'sb-tone-' + tone, className].filter(Boolean).join(' ')} {...rest}>
      {icon && <Icon name={icon} size={11} />}
      <span>{children}</span>
      {onRemove && <button type="button" className="sb-tag__close" aria-label="Bỏ" onClick={onRemove}><Icon name="close" size={9} /></button>}
    </span>
  );
}
