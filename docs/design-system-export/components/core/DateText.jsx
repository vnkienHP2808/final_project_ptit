import React from 'react';

const pad = (n) => String(n).padStart(2, '0');
function format(value, mode = 'date') {
  if (!value) return '—';
  const d = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(d.getTime())) return '—';
  const date = pad(d.getDate()) + '/' + pad(d.getMonth() + 1) + '/' + d.getFullYear();
  const time = pad(d.getHours()) + ':' + pad(d.getMinutes());
  if (mode === 'datetime') return date + ' ' + time;
  if (mode === 'time') return time;
  if (mode === 'month') return 'Tháng ' + pad(d.getMonth() + 1) + '/' + d.getFullYear();
  if (mode === 'relative') {
    const diff = (Date.now() - d.getTime()) / 1000;
    if (diff < 60) return 'Vừa xong';
    if (diff < 3600) return Math.floor(diff / 60) + ' phút trước';
    if (diff < 86400) return Math.floor(diff / 3600) + ' giờ trước';
    if (diff < 172800) return 'Hôm qua, ' + time;
    return date;
  }
  return date;
}

export function DateText({ value, mode = 'date', className = '', style }) {
  const iso = value ? new Date(value).toISOString?.() : undefined;
  return <time className={'sb-num ' + className} dateTime={iso} title={format(value, 'datetime')} style={{ whiteSpace: 'nowrap', ...style }}>{format(value, mode)}</time>;
}
DateText.format = format;
