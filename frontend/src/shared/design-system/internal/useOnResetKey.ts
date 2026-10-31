import { useEffect, useRef } from 'react'

/**
 * Gọi `onReset` mỗi khi `resetKey` đổi (bỏ qua lần render đầu).
 * Dùng cho ô nhập có chữ gõ dở: bộ lọc bấm "Xóa lọc" thì tăng resetKey để ô hiển thị lại đúng giá trị,
 * kể cả khi giá trị không đổi (vd. vẫn là null nhưng ô đang có chữ gõ sai).
 */
export function useOnResetKey(resetKey: unknown, onReset: () => void) {
  const prev = useRef(resetKey)
  const cb = useRef(onReset)
  cb.current = onReset
  useEffect(() => {
    if (Object.is(prev.current, resetKey)) return
    prev.current = resetKey
    cb.current()
  }, [resetKey])
}
