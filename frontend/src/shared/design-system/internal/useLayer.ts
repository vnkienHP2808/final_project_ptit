import { useCallback, useEffect, useRef } from 'react'
import { addLayer, isTopLayer, nextLayerOrder, removeLayer } from './layer-stack'

/**
 * Đăng ký một lớp nổi khi `active`. Nếu có `onEscape`, Esc gọi nó khi lớp này đang nằm trên cùng.
 * Lắng nghe ở pha capture của document để kiểm tra "trên cùng" trước khi lớp con kịp tự đóng và rời danh sách.
 * Trả về `wasTopAtPointerDown()`: lúc người dùng vừa nhấn chuột, lớp này có nằm trên cùng không
 * (bấm ra ngoài khi đang mở menu trong dialog thì chỉ menu đóng, dialog giữ nguyên).
 */
export function useLayer(active: boolean, onEscape?: () => void) {
  const idRef = useRef<symbol>(Symbol('layer'))
  const orderRef = useRef(0)
  const escRef = useRef(onEscape)
  const topAtPointerDown = useRef(true)
  escRef.current = onEscape

  // Lấy thứ tự ngay lúc render lần đầu ở trạng thái mở: cha render trước con nên cha có số nhỏ hơn
  if (active && orderRef.current === 0) orderRef.current = nextLayerOrder()
  if (!active) orderRef.current = 0

  useEffect(() => {
    if (!active) return
    const id = idRef.current
    addLayer(id, orderRef.current)
    const onKey = (e: KeyboardEvent) => {
      // Đang gõ bộ gõ tiếng Việt (IME) thì Esc dùng để hủy chữ đang ghép, không đóng lớp
      if (e.key !== 'Escape' || e.isComposing || !escRef.current || !isTopLayer(id)) return
      escRef.current()
    }
    const onPointerDown = () => {
      topAtPointerDown.current = isTopLayer(id)
    }
    document.addEventListener('keydown', onKey, true)
    document.addEventListener('pointerdown', onPointerDown, true)
    return () => {
      document.removeEventListener('keydown', onKey, true)
      document.removeEventListener('pointerdown', onPointerDown, true)
      removeLayer(id)
    }
  }, [active])

  return { wasTopAtPointerDown: useCallback(() => topAtPointerDown.current, []) }
}
