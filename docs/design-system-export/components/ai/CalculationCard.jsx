import React from 'react';
import { Icon } from '../core/Icon.jsx';
import { Badge } from '../core/Badge.jsx';
import { Money } from '../core/Money.jsx';
export function CalculationCard({ title = 'Cách tính', basis = 'Ước tính', rows = [], result, note }) {
  const v = (x) => (typeof x === 'number' ? <Money value={x} /> : x);
  return (
    <div className="sb-calc">
      <div className="sb-calc__head"><Icon name="calculator" size={13} />{title}{basis && <Badge tone="neutral" size="sm" dot={false}>{basis}</Badge>}</div>
      <div className="sb-calc__rows">
        {rows.map((r, i) => <div key={i} className="sb-calc__row"><span className="sb-calc__op">{r.op || ''}</span><span className="sb-calc__label">{r.label}{r.note && <small>{r.note}</small>}</span><span className="sb-calc__val">{v(r.value)}</span></div>)}
      </div>
      {result && <div className="sb-calc__result"><span>{result.label}</span><strong>{v(result.value)}</strong></div>}
      {note && <div className="sb-calc__note">{note}</div>}
    </div>
  );
}
