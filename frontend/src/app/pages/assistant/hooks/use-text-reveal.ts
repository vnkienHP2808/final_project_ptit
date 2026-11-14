import { useEffect, useState } from 'react'

/** Nhịp hiện chữ: câu dài bao nhiêu cũng hiện xong trong khoảng REVEAL_TICKS × REVEAL_TICK_MS (≈1,5 s) */
const REVEAL_TICK_MS = 30
const REVEAL_TICKS = 50
const MIN_CHARS_PER_TICK = 3

const reducedMotion = () =>
  typeof window !== 'undefined' && Boolean(window.matchMedia?.('(prefers-reduced-motion: reduce)').matches)

/** Cắt tới hết từ đang dở để không lộ nửa dấu **đậm** hay nửa nhãn [C1] */
const wordEnd = (text: string, at: number) => {
  if (at >= text.length) return text.length
  const next = text.slice(at).search(/\s/)
  return next < 0 ? text.length : at + next
}

/**
 * Hiện dần câu trả lời đã kiểm tra xong (chỉ hiệu ứng ở trình duyệt; nội dung đã có đủ từ đầu). active = false hoặc
 * người dùng chọn giảm chuyển động thì hiện hết ngay.
 */
function useTextReveal(text: string, active: boolean) {
  const animate = active && !reducedMotion()
  const [count, setCount] = useState(animate ? 0 : text.length)

  useEffect(() => {
    if (!animate) {
      setCount(text.length)
      return
    }
    const step = Math.max(MIN_CHARS_PER_TICK, Math.ceil(text.length / REVEAL_TICKS))
    const timer = setInterval(() => {
      setCount((current) => {
        const next = wordEnd(text, current + step)
        if (next >= text.length) clearInterval(timer)
        return next
      })
    }, REVEAL_TICK_MS)
    return () => clearInterval(timer)
  }, [text, animate])

  return { shown: text.slice(0, count), done: count >= text.length }
}

export { useTextReveal, REVEAL_TICK_MS, REVEAL_TICKS }
