import React from 'react';
import { Icon } from '../core/Icon.jsx';
export function Breadcrumbs({ items = [] }) {
  return (
    <nav className="sb-crumbs" aria-label="Breadcrumb">
      {items.map((it, i) => {
        const last = i === items.length - 1;
        return (
          <React.Fragment key={i}>
            {i > 0 && <span className="sb-crumbs__sep"><Icon name="right" /></span>}
            {last ? <span className="sb-crumbs__current" aria-current="page">{it.label}</span> : it.onClick ? <button type="button" onClick={it.onClick}>{it.label}</button> : it.href ? <a href={it.href}>{it.label}</a> : <span>{it.label}</span>}
          </React.Fragment>
        );
      })}
    </nav>
  );
}
