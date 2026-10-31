import React from 'react';
import { Icon } from '../core/Icon.jsx';
export function StatCard({ label, value, unit, icon, delta, deltaLabel, trend, footer, onClick }) {
  const dir = trend || (typeof delta === 'number' ? (delta > 0 ? 'up' : delta < 0 ? 'down' : 'flat') : 'flat');
  return (
    <div className="sb-stat" onClick={onClick} style={{ cursor: onClick ? 'pointer' : undefined }}>
      <span className="sb-stat__label">{icon && <Icon name={icon} size={13} />}{label}</span>
      <span className="sb-stat__value">{value}{unit && <span className="sb-stat__unit">{unit}</span>}</span>
      {(delta !== undefined || deltaLabel) && (
        <span className={'sb-stat__delta' + (dir === 'up' ? ' sb-stat__delta--up' : dir === 'down' ? ' sb-stat__delta--down' : '')}>
          {dir !== 'flat' && <Icon name={dir === 'up' ? 'rise' : 'fall'} size={12} />}
          {typeof delta === 'number' ? (delta > 0 ? '+' : delta < 0 ? '−' : '') + Math.abs(delta).toLocaleString('vi-VN', { maximumFractionDigits: 1 }) + '%' : delta}
          {deltaLabel && <span style={{ color: 'var(--text-muted)', fontWeight: 400 }}>{deltaLabel}</span>}
        </span>
      )}
      {footer}
    </div>
  );
}
