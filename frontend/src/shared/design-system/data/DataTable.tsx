import type { ReactNode } from 'react'
import { Icon } from '../core/Icon'
import { Skeleton } from '../core/Skeleton'
import { Checkbox } from '../forms/Checkbox'

export interface DataColumn<T = unknown> {
  key: string
  title: ReactNode
  /** 'num' = right-aligned tabular figures (money, quantity) */
  align?: 'left' | 'right' | 'center' | 'num'
  width?: number | string
  sortable?: boolean
  render?: (row: T) => ReactNode
  /** Dính mép phải khi bảng cuộn ngang (cột Thao tác của bảng nhiều cột) */
  sticky?: 'right'
}

export type SortState = { key: string; dir: 'asc' | 'desc' }
type RowKey = string | number

/** Dense, scannable records table with selection, sorting, skeleton loading and empty slot. */
export interface DataTableProps<T> {
  columns: DataColumn<T>[]
  rows: T[]
  /** Field name or function returning the server id — never the index */
  rowKey?: string | ((row: T) => RowKey)
  loading?: boolean
  loadingRows?: number
  /** Rendered when rows is empty — pass <StateView kind="empty" compact …/> */
  empty?: ReactNode
  selectable?: boolean
  selected?: RowKey[]
  onSelectChange?: (keys: RowKey[]) => void
  onRowClick?: (row: T) => void
  sort?: SortState
  onSort?: (sort: SortState) => void
  /** 40px rows instead of 52px */
  compact?: boolean
  stickyHeader?: boolean
  maxHeight?: number | string
  /** Hàng tổng cuối bảng (<tfoot>), ô gộp hết các cột; ẩn khi đang tải hoặc không có dòng */
  summary?: ReactNode
}

const field = (row: unknown, key: string) => (row as Record<string, unknown>)[key]

const alignOnly = (c: { align?: DataColumn['align'] }) =>
  c.align === 'right'
    ? 'sb-col-right'
    : c.align === 'center'
      ? 'sb-col-center'
      : c.align === 'num'
        ? 'sb-col-num'
        : undefined

const alignCls = (c: { align?: DataColumn['align']; sticky?: 'right' }) =>
  [alignOnly(c), c.sticky === 'right' && 'sb-col-sticky-right'].filter(Boolean).join(' ') || undefined

export function DataTable<T>({
  columns = [],
  rows = [],
  rowKey = 'id',
  loading = false,
  loadingRows = 5,
  empty,
  selectable = false,
  selected = [],
  onSelectChange,
  onRowClick,
  sort,
  onSort,
  compact = false,
  stickyHeader = true,
  maxHeight,
  summary
}: DataTableProps<T>) {
  const keyOf = (r: T): RowKey => (typeof rowKey === 'function' ? rowKey(r) : (field(r, rowKey) as RowKey))
  const allSel = rows.length > 0 && rows.every((r) => selected.includes(keyOf(r)))
  const someSel = !allSel && rows.some((r) => selected.includes(keyOf(r)))
  const toggleAll = () => onSelectChange?.(allSel ? [] : rows.map(keyOf))
  const toggle = (k: RowKey) =>
    onSelectChange?.(selected.includes(k) ? selected.filter((x) => x !== k) : [...selected, k])
  const colCount = columns.length + (selectable ? 1 : 0)
  return (
    <div className='sb-table-wrap' style={{ maxHeight }}>
      <table className={'sb-table' + (compact ? ' sb-table--compact' : '')}>
        <thead>
          <tr>
            {selectable && (
              <th className='sb-table__check'>
                <Checkbox checked={allSel} indeterminate={someSel} onChange={toggleAll} aria-label='Chọn tất cả' />
              </th>
            )}
            {columns.map((c) => {
              const active = sort?.key === c.key
              return (
                <th
                  key={c.key}
                  className={alignCls(c)}
                  style={{ width: c.width, position: stickyHeader || c.sticky === 'right' ? undefined : 'static' }}
                  data-sortable={c.sortable ? '' : undefined}
                  onClick={
                    c.sortable && onSort
                      ? () => onSort({ key: c.key, dir: active && sort?.dir === 'asc' ? 'desc' : 'asc' })
                      : undefined
                  }
                  aria-sort={active ? (sort?.dir === 'asc' ? 'ascending' : 'descending') : undefined}
                >
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                    {c.title}
                    {c.sortable && (
                      <Icon
                        name={active ? (sort?.dir === 'asc' ? 'up' : 'down') : 'column-height'}
                        size={10}
                        style={{ opacity: active ? 1 : 0.5 }}
                      />
                    )}
                  </span>
                </th>
              )
            })}
          </tr>
        </thead>
        <tbody>
          {loading ? (
            Array.from({ length: loadingRows }, (_, i) => (
              <tr key={'s' + i}>
                {selectable && <td className='sb-table__check' />}
                {columns.map((c) => (
                  <td key={c.key} className={alignCls(c)}>
                    <Skeleton
                      width={c.align === 'num' || c.align === 'right' ? 70 : '70%'}
                      style={{ display: 'inline-block' }}
                    />
                  </td>
                ))}
              </tr>
            ))
          ) : rows.length === 0 ? (
            <tr>
              <td colSpan={colCount} style={{ height: 'auto', padding: 0 }}>
                {empty}
              </td>
            </tr>
          ) : (
            rows.map((r) => {
              const k = keyOf(r)
              const isSel = selected.includes(k)
              return (
                <tr
                  key={k}
                  aria-selected={isSel || undefined}
                  data-clickable={onRowClick ? '' : undefined}
                  onClick={onRowClick ? () => onRowClick(r) : undefined}
                >
                  {selectable && (
                    <td className='sb-table__check' onClick={(e) => e.stopPropagation()}>
                      <Checkbox checked={isSel} onChange={() => toggle(k)} aria-label='Chọn dòng' />
                    </td>
                  )}
                  {columns.map((c) => (
                    <td key={c.key} className={alignCls(c)}>
                      {c.render ? c.render(r) : (field(r, c.key) as ReactNode)}
                    </td>
                  ))}
                </tr>
              )
            })
          )}
        </tbody>
        {summary !== undefined && !loading && rows.length > 0 && (
          <tfoot>
            <tr>
              <td colSpan={colCount} className='sb-table__summary'>
                {summary}
              </td>
            </tr>
          </tfoot>
        )}
      </table>
    </div>
  )
}
