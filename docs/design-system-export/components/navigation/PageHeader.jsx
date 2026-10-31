import React from 'react';
export function PageHeader({ title, description, meta, actions, children }) {
  return (
    <div className="sb-pagehead">
      <div className="sb-pagehead__main">
        <h1 className="sb-pagehead__title">{title}{meta}</h1>
        {description && <p className="sb-pagehead__desc">{description}</p>}
        {children}
      </div>
      {actions && <div className="sb-pagehead__actions">{actions}</div>}
    </div>
  );
}
