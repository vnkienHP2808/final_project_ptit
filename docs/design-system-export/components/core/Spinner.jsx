import React from 'react';
export function Spinner({ size = 14, label = 'Đang tải', style }) {
  return <span className="sb-spinner" role="status" aria-label={label} style={{ width: size, height: size, borderWidth: size > 20 ? 3 : 2, ...style }} />;
}
