import type { CSSProperties, SVGProps } from 'react'
import { ICON_DEFINITIONS, type IconName } from './icon-map'

/** Ant Design Outlined glyph, rendered inline with currentColor. */
export interface IconProps extends Omit<SVGProps<SVGSVGElement>, 'name' | 'ref'> {
  /** Glyph name in kebab-case, e.g. 'shopping-cart' */
  name: IconName
  /** CSS size; defaults to 1em so it follows font-size */
  size?: number | string
  /** Accessible label; omit for decorative icons */
  title?: string
  className?: string
  style?: CSSProperties
}

type SvgNode = { tag: string; attrs: Record<string, string> }

export function Icon({ name, size = '1em', title, className = '', style, ...rest }: IconProps) {
  const def = ICON_DEFINITIONS[name]
  if (!def) return null
  const icon = def.icon as { attrs: Record<string, string>; children?: SvgNode[] }
  // Chỉ vẽ <path>: vài glyph có <defs><style/></defs> rỗng, bỏ qua không ảnh hưởng hình
  const paths = (icon.children ?? []).filter((c) => c.tag === 'path')
  return (
    <svg
      viewBox={icon.attrs.viewBox}
      width={size}
      height={size}
      fill='currentColor'
      className={'sb-icon ' + className}
      style={style}
      role={title ? 'img' : undefined}
      aria-hidden={title ? undefined : true}
      aria-label={title}
      focusable='false'
      {...rest}
    >
      {paths.map((p, i) => (
        <path key={i} d={p.attrs.d} />
      ))}
    </svg>
  )
}
