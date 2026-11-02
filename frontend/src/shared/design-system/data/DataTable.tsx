import type { ReactNode } from 'react'
import { Icon } from '../core/Icon'
import { Skeleton } from '../core/Skeleton'
import { Checkbox } from '../forms/Checkbox'

// Phần tử tự xử lý cú bấm: bấm vào chúng không tính là bấm vào dòng
const INTERACTIVE =
  'button, a, input, select, textarea, label, [role="button"], [role="checkbox"], [role="switch"], [role="menuitem"], [role="option"]'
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
  /** Cột mũi tên › cuối dòng báo dòng bấm được (mặc định bật khi có onRowClick) */
  chevron?: boolean
  sort?: SortState
  onSort?: (sort: SortState) => void
  /** 40px rows instead of 52px */
  compact?: boolean
  stickyHeader?: boolean
  maxHeight?: number | string
  /** fit: phân chia cột theo tỉ lệ, tránh nội dung dài đẩy bảng rộng hơn khung. auto cho bảng nhập liệu/nhiều cột. */
  layout?: 'auto' | 'fit'
  /** Bề rộng tối thiểu khi thực sự cần cuộn trên khung nhỏ. */
  minWidth?: number | string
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
  chevron = true,
  sort,
  onSort,
  compact = false,
  stickyHeader = true,
  maxHeight,
  layout = 'auto',
  minWidth,
  summary
}: DataTableProps<T>) {
  const keyOf = (r: T): RowKey => (typeof rowKey === 'function' ? rowKey(r) : (field(r, rowKey) as RowKey))
  const allSel = rows.length > 0 && rows.every((r) => selected.includes(keyOf(r)))
  const someSel = !allSel && rows.some((r) => selected.includes(keyOf(r)))
  const toggleAll = () => onSelectChange?.(allSel ? [] : rows.map(keyOf))
  const toggle = (k: RowKey) =>
    onSelectChange?.(selected.includes(k) ? selected.filter((x) => x !== k) : [...selected, k])
  const showChevron = Boolean(onRowClick) && chevron
  const colCount = columns.length + (selectable ? 1 : 0) + (showChevron ? 1 : 0)
  const totalWidth =
    columns.reduce((sum, c) => sum + (typeof c.width === 'number' ? c.width : 180), 0) +
    (selectable ? 36 : 0) +
    (showChevron ? 40 : 0)
  const proportionalWidth = (width: number) => `${(width / totalWidth) * 100}%`
  const open = (e: { target: EventTarget; currentTarget: HTMLTableRowElement }, r: T) => {
    // Bấm nút, link hay ô nhập trong dòng thì chỉ chạy việc của phần tử đó, không mở dòng
    const hit = (e.target as Element).closest(INTERACTIVE)
    if (hit && e.currentTarget.contains(hit)) return
    onRowClick?.(r)
  }
  return (
    <div className='sb-table-wrap' style={{ maxHeight }}>
      <table
        className={'sb-table' + (compact ? ' sb-table--compact' : '') + (layout === 'fit' ? ' sb-table--fit' : '')}
        style={{ minWidth: minWidth ?? (layout === 'fit' ? columns.length * 96 : undefined) }}
      >
        <thead>
          <tr>
            {selectable && (
              <th className='sb-table__check' style={layout === 'fit' ? { width: proportionalWidth(36) } : undefined}>
                <Checkbox checked={allSel} indeterminate={someSel} onChange={toggleAll} aria-label='Chọn tất cả' />
              </th>
            )}
            {columns.map((c) => {
              const active = sort?.key === c.key
              return (
                <th
                  key={c.key}
                  className={alignCls(c)}
                  style={{
                    width: layout === 'fit' ? proportionalWidth(typeof c.width === 'number' ? c.width : 180) : c.width,
                    position: stickyHeader || c.sticky === 'right' ? undefined : 'static'
                  }}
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
            {showChevron && (
              <th
                className='sb-table__chevron'
                aria-hidden='true'
                style={layout === 'fit' ? { width: proportionalWidth(40) } : undefined}
              />
            )}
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
                {showChevron && <td className='sb-table__chevron' />}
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
                  tabIndex={onRowClick ? 0 : undefined}
                  onClick={onRowClick ? (e) => open(e, r) : undefined}
                  onKeyDown={
                    onRowClick
                      ? (e) => {
                          // Chỉ khi focus đang ở chính dòng: Enter/Space trên nút bên trong vẫn là của nút
                          if (e.target !== e.currentTarget || (e.key !== 'Enter' && e.key !== ' ')) return
                          e.preventDefault()
                          onRowClick(r)
                        }
                      : undefined
                  }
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
                  {showChevron && (
                    <td className='sb-table__chevron'>
                      <Icon name='right' size={11} />
                    </td>
                  )}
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
