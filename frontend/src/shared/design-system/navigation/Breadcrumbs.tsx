import { Fragment, type ReactNode } from 'react'
import { Icon } from '../core/Icon'

export interface Crumb {
  label: ReactNode
  href?: string
  onClick?: () => void
}

export interface BreadcrumbsProps {
  items: Crumb[]
}

export function Breadcrumbs({ items = [] }: BreadcrumbsProps) {
  return (
    <nav className='sb-crumbs' aria-label='Breadcrumb'>
      {items.map((it, i) => {
        const last = i === items.length - 1
        return (
          <Fragment key={i}>
            {i > 0 && (
              <span className='sb-crumbs__sep'>
                <Icon name='right' />
              </span>
            )}
            {last ? (
              <span className='sb-crumbs__current' aria-current='page'>
                {it.label}
              </span>
            ) : it.onClick ? (
              <button type='button' onClick={it.onClick}>
                {it.label}
              </button>
            ) : it.href ? (
              <a href={it.href}>{it.label}</a>
            ) : (
              <span>{it.label}</span>
            )}
          </Fragment>
        )
      })}
    </nav>
  )
}
