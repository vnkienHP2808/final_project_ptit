import { useCallback, useEffect, useRef, useState } from 'react'

/**
 * Nhịp hiện chữ theo kiểu Claude: chữ chảy đều theo thời gian thực (requestAnimationFrame), không bung theo cục.
 * Tốc độ gốc REVEAL_CPS ký tự/giây; câu dài thì nhanh dần để xong trong khoảng REVEAL_MAX_MS.
 */
const REVEAL_CPS = 90
const REVEAL_MAX_MS = 7000

const reducedMotion = () =>
  typeof window !== 'undefined' && Boolean(window.matchMedia?.('(prefers-reduced-motion: reduce)').matches)

/** Số ký tự mỗi giây cho một câu dài `length` */
const revealSpeed = (length: number) => Math.max(REVEAL_CPS, length / (REVEAL_MAX_MS / 1000))

/**
 * Điểm cắt an toàn ở vị trí `at`: hết từ đang dở (không lộ nửa nhãn [C1]); trong dòng bảng thì tới hết dòng để mỗi
 * hàng hiện nguyên vẹn.
 */
function safeCut(text: string, at: number): number {
  if (at >= text.length) return text.length
  const lineStart = text.lastIndexOf('\n', at - 1) + 1
  if (
    text
      .slice(lineStart, at + 1)
      .trimStart()
      .startsWith('|')
  ) {
    const lineEnd = text.indexOf('\n', at)
    return lineEnd < 0 ? text.length : lineEnd
  }
  const next = text.slice(at).search(/\s/)
  return next < 0 ? text.length : at + next
}

/** Phần đã hiện: dấu ** đang mở được đóng tạm để chữ đậm dở vẫn hiện đậm, không lộ dấu sao */
function visiblePart(text: string, count: number): string {
  const shown = text.slice(0, count)
  return (shown.match(/\*\*/g)?.length ?? 0) % 2 ? shown + '**' : shown
}

/**
 * Hiện dần câu trả lời đã kiểm tra xong (chỉ là hiệu ứng: nội dung đã đủ từ đầu). active = false hoặc người dùng chọn
 * giảm chuyển động thì hiện hết ngay. finish() hiện hết ngay (người dùng bấm vào câu trả lời).
 */
function useTextReveal(text: string, active: boolean) {
  const animate = active && !reducedMotion()
  const [count, setCount] = useState(animate ? 0 : text.length)
  const frame = useRef<number | null>(null)

  const stop = () => {
    if (frame.current !== null) cancelAnimationFrame(frame.current)
    frame.current = null
  }

  useEffect(() => {
    if (!animate) {
      setCount(text.length)
      return
    }
    const speed = revealSpeed(text.length)
    let started: number | null = null
    const tick = (now: number) => {
      started ??= now
      const next = safeCut(text, Math.ceil(((now - started) / 1000) * speed))
      setCount((current) => Math.max(current, next))
      frame.current = next >= text.length ? null : requestAnimationFrame(tick)
    }
    frame.current = requestAnimationFrame(tick)
    return stop
  }, [text, animate])

  const finish = useCallback(() => {
    stop()
    setCount(text.length)
  }, [text])

  const done = count >= text.length
  return { shown: done ? text : visiblePart(text, count), done, finish }
}

export { useTextReveal, safeCut, visiblePart, revealSpeed, REVEAL_CPS, REVEAL_MAX_MS }
