import React from 'react';
import { Icon } from './Icon.jsx';
import { Spinner } from './Spinner.jsx';

export function Button({ variant = 'secondary', size = 'md', icon, iconRight, loading = false, block = false, disabled, children, className = '', type = 'button', as, href, ...rest }) {
  const cls = ['sb-btn', 'sb-btn--' + variant, size !== 'md' && 'sb-btn--' + size, block && 'sb-btn--block', className].filter(Boolean).join(' ');
  const iconSize = size === 'sm' ? 13 : size === 'lg' ? 16 : 14;
  const content = (
    <>
      {loading ? <Spinner size={iconSize} /> : icon ? <Icon name={icon} size={iconSize} /> : null}
      {children}
      {iconRight && !loading ? <Icon name={iconRight} size={iconSize - 2} /> : null}
    </>
  );
  if (href) return <a href={href} className={cls} aria-disabled={disabled || undefined} {...rest}>{content}</a>;
  return <button type={type} className={cls} disabled={disabled || loading} aria-busy={loading || undefined} {...rest}>{content}</button>;
}
