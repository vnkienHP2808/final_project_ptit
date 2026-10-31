import React from 'react';
import { Icon } from '../core/Icon.jsx';

export function Sidebar({ sections = [], activeKey, onNavigate, role, collapsed = false, onToggleCollapse, logoSrc, productName = 'SmallBiz Manager', workspaceName }) {
  const visible = (it) => !it.roles || !role || it.roles.includes(role);
  return (
    <aside className={'sb-sidebar' + (collapsed ? ' sb-sidebar--collapsed' : '')} aria-label="Điều hướng chính">
      <div className="sb-sidebar__brand">
        {logoSrc && <img src={logoSrc} alt="" />}
        <span className="sb-sidebar__brand-name">{productName}{workspaceName && <small>{workspaceName}</small>}</span>
      </div>
      <nav className="sb-sidebar__nav">
        {sections.map((sec, si) => {
          const items = (sec.items || []).filter(visible);
          if (!items.length) return null;
          return (
            <React.Fragment key={sec.title || si}>
              {sec.title && <div className="sb-sidebar__group">{sec.title}</div>}
              {items.map((it) => (
                <button key={it.key} type="button" title={collapsed ? it.label : undefined}
                  className={'sb-navitem' + (activeKey === it.key ? ' sb-navitem--active' : '') + (it.ai ? ' sb-navitem--ai' : '')}
                  aria-current={activeKey === it.key ? 'page' : undefined} onClick={() => onNavigate && onNavigate(it.key)}>
                  <span className="sb-navitem__icon"><Icon name={it.icon || 'appstore'} /></span>
                  <span className="sb-navitem__label">{it.label}</span>
                  {it.count ? <span className="sb-navitem__count">{it.count}</span> : null}
                </button>
              ))}
            </React.Fragment>
          );
        })}
      </nav>
      {onToggleCollapse && (
        <div className="sb-sidebar__foot">
          <button type="button" className="sb-navitem" onClick={onToggleCollapse} aria-label={collapsed ? 'Mở rộng menu' : 'Thu gọn menu'}>
            <span className="sb-navitem__icon"><Icon name={collapsed ? 'menu-unfold' : 'menu-fold'} /></span>
            <span className="sb-navitem__label">Thu gọn</span>
          </button>
        </div>
      )}
    </aside>
  );
}
