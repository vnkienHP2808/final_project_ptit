export interface AvatarProps {
  name: string
  src?: string
  size?: number
  tone?: 'blue' | 'slate' | 'ai'
}

const initials = (name = '') =>
  name
    .trim()
    .split(/\s+/)
    .slice(-2)
    .map((w) => w[0])
    .join('')
    .toUpperCase()

export function Avatar({ name, src, size = 32, tone = 'blue' }: AvatarProps) {
  const bg = tone === 'slate' ? 'var(--slate-600)' : tone === 'ai' ? 'var(--ai-accent)' : 'var(--blue-600)'
  return (
    <span
      className='sb-avatar'
      style={{ width: size, height: size, fontSize: Math.round(size * 0.38), background: bg }}
      aria-label={name}
    >
      {src ? <img src={src} alt='' style={{ width: '100%', height: '100%', objectFit: 'cover' }} /> : initials(name)}
    </span>
  )
}
