import { Icon } from '../core/Icon'
import { Select } from '../forms/Select'

export interface PaginationProps {
  /** 1-based page */
  page: number
  pageSize: number
  total: number
  /** Noun for the range label, e.g. 'sản phẩm', 'hóa đơn' */
  unit?: string
  onChange?: (page: number) => void
  /** Có thì hiện ô chọn số dòng mỗi trang */
  onPageSizeChange?: (size: number) => void
  pageSizeOptions?: number[]
}

export function Pagination({
  page = 1,
  pageSize = 20,
  total = 0,
  unit = 'bản ghi',
  onChange,
  onPageSizeChange,
  pageSizeOptions = [10, 20, 50]
}: PaginationProps) {
  const pages = Math.max(1, Math.ceil(total / pageSize))
  const from = total ? (page - 1) * pageSize + 1 : 0
  const to = Math.min(total, page * pageSize)
  const list: Array<number | '…'> = []
  for (let p = 1; p <= pages; p++) {
    if (p === 1 || p === pages || Math.abs(p - page) <= 1) list.push(p)
    else if (list[list.length - 1] !== '…') list.push('…')
  }
  const go = (p: number) => {
    if (onChange && p >= 1 && p <= pages) onChange(p)
  }
  return (
    <div className='sb-pager'>
      <span className='sb-num'>
        {from.toLocaleString('vi-VN')}–{to.toLocaleString('vi-VN')} trong {total.toLocaleString('vi-VN')} {unit}
      </span>
      <div className='sb-pager__pages'>
        {onPageSizeChange && (
          <Select
            size='sm'
            aria-label='Số dòng mỗi trang'
            className='sb-pager__size'
            value={pageSize}
            onChange={(e) => onPageSizeChange(Number(e.target.value))}
            options={pageSizeOptions.map((n) => ({ value: n, label: `${n} / trang` }))}
          />
        )}
        <button
          type='button'
          className='sb-pager__btn'
          disabled={page <= 1}
          onClick={() => go(page - 1)}
          aria-label='Trang trước'
        >
          <Icon name='left' size={11} />
        </button>
        {list.map((p, i) =>
          p === '…' ? (
            <span key={'e' + i} style={{ padding: '0 4px' }}>
              …
            </span>
          ) : (
            <button
              key={p}
              type='button'
              className='sb-pager__btn'
              aria-current={p === page ? 'page' : undefined}
              onClick={() => go(p)}
            >
              {p}
            </button>
          )
        )}
        <button
          type='button'
          className='sb-pager__btn'
          disabled={page >= pages}
          onClick={() => go(page + 1)}
          aria-label='Trang sau'
        >
          <Icon name='right' size={11} />
        </button>
      </div>
    </div>
  )
}
