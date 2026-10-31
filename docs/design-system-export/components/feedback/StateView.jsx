import React from 'react';
import { Icon } from '../core/Icon.jsx';
import { Spinner } from '../core/Spinner.jsx';
const PRESET = {
  empty: { icon: 'inbox', bg: 'var(--slate-100)', fg: 'var(--slate-500)', title: 'Chưa có dữ liệu' },
  'no-results': { icon: 'file-search', bg: 'var(--slate-100)', fg: 'var(--slate-500)', title: 'Không tìm thấy kết quả phù hợp' },
  error: { icon: 'close-circle', bg: 'var(--red-50)', fg: 'var(--red-600)', title: 'Không tải được dữ liệu' },
  permission: { icon: 'lock', bg: 'var(--amber-50)', fg: 'var(--amber-700)', title: 'Không có quyền truy cập' },
  loading: { icon: null, bg: 'var(--blue-50)', fg: 'var(--blue-600)', title: 'Đang tải dữ liệu…' },
  offline: { icon: 'global', bg: 'var(--slate-100)', fg: 'var(--slate-500)', title: 'Mất kết nối' }
};
export function StateView({ kind = 'empty', title, description, icon, actions, code, compact = false }) {
  const p = PRESET[kind] || PRESET.empty;
  return (
    <div className={'sb-state' + (compact ? ' sb-state--compact' : '')} role={kind === 'error' ? 'alert' : undefined}>
      <span className="sb-state__icon" style={{ background: p.bg, color: p.fg, width: compact ? 40 : 52, height: compact ? 40 : 52, fontSize: compact ? 18 : 24 }}>{kind === 'loading' ? <Spinner size={compact ? 18 : 22} /> : <Icon name={icon || p.icon} />}</span>
      <h3 className="sb-state__title">{title || p.title}</h3>
      {description && <p className="sb-state__desc">{description}</p>}
      {code && <span className="sb-state__code">{code}</span>}
      {actions && <div className="sb-state__actions">{actions}</div>}
    </div>
  );
}
