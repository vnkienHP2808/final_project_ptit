import type { CSSProperties } from 'react'

export interface SkeletonProps {
  width?: number | string
  height?: number | string
  radius?: number | string
  lines?: number
  gap?: number
  style?: CSSProperties
}

export function Skeleton({ width = '100%', height = 12, radius, lines, gap = 8, style }: SkeletonProps) {
  if (lines)
    return (
      <span style={{ display: 'flex', flexDirection: 'column', gap, width }}>
        {Array.from({ length: lines }, (_, i) => (
          <span
            key={i}
            className='sb-skeleton'
            style={{ height, width: i === lines - 1 ? '60%' : '100%', borderRadius: radius }}
          />
        ))}
      </span>
    )
  return <span className='sb-skeleton' style={{ width, height, borderRadius: radius, ...style }} />
}
