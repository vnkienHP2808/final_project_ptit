import { Icon } from '../core/Icon'
import type { IconName } from '../core/icon-map'

export interface ThumbProps {
  src?: string
  alt?: string
  size?: number
  icon?: IconName
}

export function Thumb({ src, alt = '', size = 40, icon = 'picture' }: ThumbProps) {
  return (
    <span className='sb-thumb' style={{ width: size, height: size }}>
      {src ? <img src={src} alt={alt} /> : <Icon name={icon} size={Math.round(size * 0.42)} />}
    </span>
  )
}
