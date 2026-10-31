import React from 'react';
export function Textarea({ error, className = '', style, ...rest }) {
  return <textarea className={'sb-textarea ' + className} style={{ borderColor: error ? 'var(--red-500)' : undefined, ...style }} aria-invalid={error ? true : undefined} {...rest} />;
}
