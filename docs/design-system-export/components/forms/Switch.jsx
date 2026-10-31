import React from 'react';
export function Switch({ label, checked, disabled, onChange }) {
  return (
    <label className="sb-switch" style={{ cursor: disabled ? 'not-allowed' : undefined, color: disabled ? 'var(--text-disabled)' : undefined }}>
      <input type="checkbox" role="switch" checked={!!checked} disabled={disabled} onChange={onChange} />
      <span className="sb-switch__track" />
      {label && <span>{label}</span>}
    </label>
  );
}
