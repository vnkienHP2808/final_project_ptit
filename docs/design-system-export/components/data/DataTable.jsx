import React from 'react';
import { Icon } from '../core/Icon.jsx';
import { Checkbox } from '../forms/Checkbox.jsx';
import { Skeleton } from '../core/Skeleton.jsx';

export function DataTable({ columns = [], rows = [], rowKey = 'id', loading = false, loadingRows = 5, empty, selectable = false, selected = [], onSelectChange, onRowClick, sort, onSort, compact = false, stickyHeader = true, maxHeight }) {
  const keyOf = (r) => (typeof rowKey === 'function' ? rowKey(r) : r[rowKey]);
  const allSel = rows.length > 0 && rows.every((r) => selected.includes(keyOf(r)));
  const someSel = !allSel && rows.some((r) => selected.includes(keyOf(r)));
  const toggleAll = () => onSelectChange && onSelectChange(allSel ? [] : rows.map(keyOf));
  const toggle = (k) => onSelectChange && onSelectChange(selected.includes(k) ? selected.filter((x) => x !== k) : [...selected, k]);
  const alignCls = (c) => (c.align === 'right' ? 'sb-col-right' : c.align === 'center' ? 'sb-col-center' : c.align === 'num' ? 'sb-col-num' : undefined);
  const colCount = columns.length + (selectable ? 1 : 0);
  return (
    <div className="sb-table-wrap" style={{ maxHeight }}>
      <table className={'sb-table' + (compact ? ' sb-table--compact' : '')}>
        <thead>
          <tr>
            {selectable && <th className="sb-table__check"><Checkbox checked={allSel} indeterminate={someSel} onChange={toggleAll} aria-label="Chọn tất cả" /></th>}
            {columns.map((c) => {
              const active = sort && sort.key === c.key;
              return (
                <th key={c.key} className={alignCls(c)} style={{ width: c.width, position: stickyHeader ? undefined : 'static' }} data-sortable={c.sortable ? '' : undefined}
                  onClick={c.sortable && onSort ? () => onSort({ key: c.key, dir: active && sort.dir === 'asc' ? 'desc' : 'asc' }) : undefined} aria-sort={active ? (sort.dir === 'asc' ? 'ascending' : 'descending') : undefined}>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>{c.title}{c.sortable && <Icon name={active ? (sort.dir === 'asc' ? 'up' : 'down') : 'column-height'} size={10} style={{ opacity: active ? 1 : 0.5 }} />}</span>
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {loading ? Array.from({ length: loadingRows }, (_, i) => (
            <tr key={'s' + i}>{selectable && <td className="sb-table__check" />}{columns.map((c) => <td key={c.key} className={alignCls(c)}><Skeleton width={c.align === 'num' || c.align === 'right' ? 70 : '70%'} style={{ display: 'inline-block' }} /></td>)}</tr>
          )) : rows.length === 0 ? (
            <tr><td colSpan={colCount} style={{ height: 'auto', padding: 0 }}>{empty}</td></tr>
          ) : rows.map((r) => {
            const k = keyOf(r);
            const isSel = selected.includes(k);
            return (
              <tr key={k} aria-selected={isSel || undefined} data-clickable={onRowClick ? '' : undefined} onClick={onRowClick ? () => onRowClick(r) : undefined}>
                {selectable && <td className="sb-table__check" onClick={(e) => e.stopPropagation()}><Checkbox checked={isSel} onChange={() => toggle(k)} aria-label="Chọn dòng" /></td>}
                {columns.map((c) => <td key={c.key} className={alignCls(c)}>{c.render ? c.render(r) : r[c.key]}</td>)}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
