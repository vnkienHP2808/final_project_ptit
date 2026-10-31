import React from 'react';
import { Money } from '../core/Money.jsx';
export function TransactionSummary({ lines = [], total, meta }) {
  const val = (v) => (typeof v === 'number' ? <Money value={v} /> : v);
  return (
    <div className="sb-txsum">
      {lines.map((l, i) => (
        <div key={i} className={'sb-txsum__row' + (l.sub ? ' sb-txsum__row--sub' : '')}>
          <span>{l.label}</span>
          <strong style={{ color: l.tone === 'negative' ? 'var(--money-negative)' : l.tone === 'positive' ? 'var(--money-positive)' : undefined }}>{val(l.value)}</strong>
        </div>
      ))}
      {total && <div className="sb-txsum__total"><span>{total.label}</span><strong>{val(total.value)}</strong></div>}
      {meta && <div className="sb-txsum__meta">{meta}</div>}
    </div>
  );
}
