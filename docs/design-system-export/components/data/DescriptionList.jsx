import React from 'react';
export function DescriptionList({ items = [], layout = 'rows', columns = 1 }) {
  if (layout === 'stacked') return <dl className="sb-dl sb-dl--stacked">{items.map((it, i) => <div key={i}><dt>{it.label}</dt><dd>{it.value ?? '—'}</dd></div>)}</dl>;
  return <dl className={'sb-dl' + (columns === 2 ? ' sb-dl--2col' : '')}>{items.map((it, i) => <React.Fragment key={i}><dt>{it.label}</dt><dd>{it.value ?? '—'}</dd></React.Fragment>)}</dl>;
}
