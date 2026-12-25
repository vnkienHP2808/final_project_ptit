import { useCallback, useEffect, type KeyboardEvent, type RefObject } from 'react'

const FOCUSABLE =
  'a[href],button:not([disabled]),input:not([disabled]):not([type=hidden]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])'

const lastOf = <T>(list: T[]): T | undefined => list[list.length - 1]

const focusablesIn = (root: HTMLElement) => Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE))

/**
 * Quản lý focus cho hộp thoại modal:
 * - mở: đưa focus vào phần tử có data-autofocus, nếu không có thì ô đầu tiên trong thân hộp,
 *   nếu thân không có ô nào (hộp xác nhận) thì nút cuối ở chân hộp (nút chính);
 * - Tab / Shift+Tab đi vòng trong hộp, không lọt ra trang phía sau;
 * - đóng: trả focus về phần tử đã mở hộp.
 */
export function useDialogFocus(open: boolean, panelRef: RefObject<HTMLElement | null>) {
  useEffect(() => {
    if (!open) return
    const opener = document.activeElement as HTMLElement | null
    // Chờ một khung hình: menu vừa đóng (vd. menu tài khoản) trả focus về nút của nó, ta lấy lại sau đó
    const raf = requestAnimationFrame(() => {
      const panel = panelRef.current
      if (!panel || panel.contains(document.activeElement)) return
      const target =
        panel.querySelector<HTMLElement>('[data-autofocus]') ??
        panel.querySelector<HTMLElement>(`.sb-dialog__body :is(${FOCUSABLE})`) ??
        lastOf(focusablesIn(panel.querySelector<HTMLElement>('.sb-dialog__foot') ?? panel)) ??
        panel
      target.focus()
    })
    return () => {
      cancelAnimationFrame(raf)
      if (opener && opener.isConnected && opener !== document.body) opener.focus()
    }
  }, [open, panelRef])

  return useCallback(
    (e: KeyboardEvent<HTMLElement>) => {
      const panel = panelRef.current
      // Phím từ lớp con nằm ngoài DOM của hộp (menu trong portal) thì để lớp đó tự xử lý
      if (e.key !== 'Tab' || !panel || !panel.contains(document.activeElement)) return
      const items = focusablesIn(panel)
      if (items.length === 0) {
        e.preventDefault()
        return
      }
      const first = items[0]
      const last = items[items.length - 1]
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault()
        last.focus()
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault()
        first.focus()
      }
    },
    [panelRef]
  )
}
