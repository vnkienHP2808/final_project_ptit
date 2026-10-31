import React from 'react';
import { Icon } from '../core/Icon.jsx';
export function Field({ label, required, hint, error, htmlFor, children, style, className = '' }) {
  return (
    <div className={'sb-field ' + className} style={style}>
      {label && <label className="sb-field__label" htmlFor={htmlFor}>{label}{required && <span className="sb-field__req" aria-hidden="true">*</span>}</label>}
      {children}
      {error ? <span className="sb-field__error" role="alert"><Icon name="exclamation-circle" size={12} />{error}</span> : hint ? <span className="sb-field__hint">{hint}</span> : null}
    </div>
  );
}
