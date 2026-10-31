import React from 'react';
import { Icon } from '../core/Icon.jsx';
export function Thumb({ src, alt = '', size = 40, icon = 'picture' }) {
  return <span className="sb-thumb" style={{ width: size, height: size }}>{src ? <img src={src} alt={alt} /> : <Icon name={icon} size={Math.round(size * 0.42)} />}</span>;
}
