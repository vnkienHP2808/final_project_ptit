import React from 'react';
import { Icon } from '../core/Icon.jsx';
import { Avatar } from '../core/Avatar.jsx';

export function TopBar({ title, children, search, actions, user, onUserClick }) {
  return (
    <header className="sb-topbar">
      <div className="sb-topbar__title">{title}{children}</div>
      {search && <div className="sb-topbar__search">{search}</div>}
      <div className="sb-topbar__actions">
        {actions}
        {user && <>
          <span className="sb-topbar__divider" />
          <button type="button" className="sb-topbar__user" onClick={onUserClick} aria-label="Mở menu tài khoản">
            <Avatar name={user.name} size={32} />
            <span><span className="sb-topbar__user-name">{user.name}</span><span className="sb-topbar__user-role">{user.role}</span></span>
            <Icon name="down" size={10} style={{ color: 'var(--slate-400)' }} />
          </button>
        </>}
      </div>
    </header>
  );
}
