import type { CSSProperties, ReactNode } from 'react'

export interface DividerProps {
  label?: ReactNode
}

export function Divider({ label }: DividerProps) {
  if (!label) return <hr className='sb-divider' />
  return (
    <div className='sb-divider sb-divider--label' role='separator'>
      <span>{label}</span>
    </div>
  )
}

export interface TextProps {
  tone?: 'strong' | 'body' | 'secondary' | 'muted'
  size?: 'xs' | 'sm' | 'md' | 'lg'
  weight?: 400 | 500 | 600 | 700
  mono?: boolean
  as?: 'span' | 'p' | 'div'
  className?: string
  style?: CSSProperties
  children?: ReactNode
}

const TEXT_SIZE = { xs: 'var(--text-xs)', sm: 'var(--text-sm)', md: 'var(--text-base)', lg: 'var(--text-lg)' }

export function Text({
  tone = 'body',
  size,
  weight,
  mono,
  as: Tag = 'span',
  className = '',
  style,
  children
}: TextProps) {
  return (
    <Tag
      className={className || undefined}
      style={{
        color: `var(--text-${tone})`,
        fontSize: size ? TEXT_SIZE[size] : undefined,
        fontWeight: weight,
        fontFamily: mono ? 'var(--font-mono)' : undefined,
        ...style
      }}
    >
      {children}
    </Tag>
  )
}

export interface HeadingProps {
  level: 1 | 2 | 3 | 4
  className?: string
  children?: ReactNode
}

// Cỡ chữ theo vai trò trong tokens/typography.css: h1 = tiêu đề trang 24px
const HEADING_FONT = { 1: 'var(--type-h1)', 2: 'var(--type-h2)', 3: 'var(--type-h3)', 4: 'var(--type-label)' }

export function Heading({ level, className = '', children }: HeadingProps) {
  const Tag = `h${level}` as const
  return (
    <Tag className={className || undefined} style={{ font: HEADING_FONT[level], color: 'var(--text-strong)' }}>
      {children}
    </Tag>
  )
}
