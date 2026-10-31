import React from 'react';

function format(value, { unit = 'đ', signed = false, compact = false } = {}) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—';
  const n = Math.round(Number(value));
  const abs = Math.abs(n);
  let body;
  if (compact && abs >= 1e9) body = (abs / 1e9).toLocaleString('vi-VN', { maximumFractionDigits: 2 }) + ' tỷ';
  else if (compact && abs >= 1e6) body = (abs / 1e6).toLocaleString('vi-VN', { maximumFractionDigits: 1 }) + ' tr';
  else body = abs.toLocaleString('vi-VN');
  const sign = n < 0 ? '−' : signed && n > 0 ? '+' : '';
  return sign + body + (unit ? ' ' + unit : '');
}

export function Money({ value, unit = 'đ', signed = false, compact = false, tone = 'none', strong = false, className = '', style }) {
  const n = Number(value);
  const toneCls = tone === 'auto' ? (n > 0 ? 'sb-money--positive' : n < 0 ? 'sb-money--negative' : '') : tone === 'positive' ? 'sb-money--positive' : tone === 'negative' ? 'sb-money--negative' : '';
  const text = format(value, { unit: null, signed, compact });
  return (
    <span className={['sb-money', toneCls, className].filter(Boolean).join(' ')} style={{ fontWeight: strong ? 600 : undefined, ...style }} title={format(value, { unit, signed })}>
      {text}{unit && text !== '—' ? <span className="sb-money__unit">{unit}</span> : null}
    </span>
  );
}
Money.format = format;
