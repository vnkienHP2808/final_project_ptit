import React from 'react';
import { Icon } from './Icon.jsx';

export function Badge({ tone = 'neutral', dot = true, icon, size = 'md', children, className = '', ...rest }) {
  return (
    <span className={['sb-badge', 'sb-tone-' + tone, size === 'sm' && 'sb-badge--sm', className].filter(Boolean).join(' ')} {...rest}>
      {icon ? <Icon name={icon} size={size === 'sm' ? 10 : 12} /> : dot ? <span className="sb-badge__dot" /> : null}
      <span>{children}</span>
    </span>
  );
}
