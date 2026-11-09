import { Fragment, type ReactNode } from 'react'

export interface DescriptionItem {
  label: ReactNode
  value?: ReactNode
}

export interface DescriptionListProps {
  items: DescriptionItem[]
  /** rows = label left / value right; stacked = label above value in a responsive grid */
  layout?: 'rows' | 'stacked'
  columns?: 1 | 2
}

export function DescriptionList({ items = [], layout = 'rows', columns = 1 }: DescriptionListProps) {
  if (layout === 'stacked')
    return (
      <dl className='sb-dl sb-dl--stacked'>
        {items.map((it, i) => (
          <div key={i}>
            <dt>{it.label}</dt>
            <dd>{it.value ?? '—'}</dd>
          </div>
        ))}
      </dl>
    )
  return (
    <dl className={'sb-dl' + (columns === 2 ? ' sb-dl--2col' : '')}>
      {items.map((it, i) => (
        <Fragment key={i}>
          <dt>{it.label}</dt>
          <dd>{it.value ?? '—'}</dd>
        </Fragment>
      ))}
    </dl>
  )
}
