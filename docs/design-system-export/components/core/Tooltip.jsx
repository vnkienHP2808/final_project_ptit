import React from 'react';
export function Tooltip({ content, placement = 'top', children }) {
  return <span className={'sb-tooltip' + (placement === 'right' ? ' sb-tooltip--right' : '')}>{children}<span className="sb-tooltip__bubble" role="tooltip">{content}</span></span>;
}
