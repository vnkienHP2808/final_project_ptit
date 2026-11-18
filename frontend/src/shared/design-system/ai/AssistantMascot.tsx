import { useEffect, useRef } from 'react'
import { Mascot } from 'page-mascot'

/**
 * Gương mặt của Trợ lý AI: nhân vật "toaster" của thư viện page-mascot (MIT, Kamran Ahmed). Hai ảnh sprite 3×3 nằm
 * trong public/mascots: 9 hướng nhìn và 9 biểu cảm.
 */
const ASSISTANT_MASCOT = {
  directions: '/mascots/toaster-directions.webp',
  reactions: '/mascots/toaster-reactions.webp'
}

/** Ảnh tĩnh (ô giữa: nhìn thẳng) cho avatar nhỏ cạnh tên "Trợ lý AI" và tiêu đề panel; không theo chuột */
export function AssistantAvatar({ size = 22 }: { size?: number }) {
  return (
    <span
      className='sb-mascot-avatar'
      aria-hidden='true'
      style={{ width: size, height: size, backgroundImage: `url(${ASSISTANT_MASCOT.directions})` }}
    />
  )
}

/**
 * Nhân vật động cho màn hình chào: đầu nhìn theo con trỏ, bấm vào thì đổi biểu cảm. Thư viện đặt sẵn nhãn tiếng Anh
 * "Boop the …" cho nút; nhãn được đổi sang tiếng Việt sau khi gắn (React không đặt lại vì prop không đổi).
 */
export function AssistantMascot({ size = 96 }: { size?: number }) {
  const wrap = useRef<HTMLDivElement>(null)
  useEffect(() => {
    wrap.current?.querySelector('button')?.setAttribute('aria-label', 'Trợ lý thuế (bấm để chào)')
  }, [])
  return (
    <div ref={wrap} className='sb-mascot'>
      <Mascot directions={ASSISTANT_MASCOT.directions} reactions={ASSISTANT_MASCOT.reactions} size={size} />
    </div>
  )
}
