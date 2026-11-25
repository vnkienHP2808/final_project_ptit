import type { ReactNode } from 'react'

export interface PageHeaderProps {
  title: ReactNode
  /** One sentence on what the page manages */
  description?: ReactNode
  /** Inline after the title — count Tag or StatusBadge */
  meta?: ReactNode
  /** Right-aligned buttons; primary action last */
  actions?: ReactNode
  children?: ReactNode
}

export function PageHeader({ title, description, meta, actions, children }: PageHeaderProps) {
  return (
    <div className='sb-pagehead'>
      <div className='sb-pagehead__main'>
        <h1 className='sb-pagehead__title'>
          {title}
          {meta}
        </h1>
        {description && <p className='sb-pagehead__desc'>{description}</p>}
        {children}
      </div>
      {actions && <div className='sb-pagehead__actions'>{actions}</div>}
    </div>
  )
}
