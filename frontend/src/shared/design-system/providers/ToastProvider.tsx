import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { Toast, ToastStack } from '../feedback/Toast'
import { ToastContext, type ToastApi, type ToastTone } from './toast-context'

interface ToastItem {
  id: number
  tone: ToastTone
  title: string
  description?: ReactNode
}

const MAX_TOASTS = 4
// Lỗi để lâu hơn cho người dùng kịp đọc
const DURATION_MS: Record<ToastTone, number> = { success: 4000, info: 4000, warning: 4000, danger: 6000 }

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([])
  const nextId = useRef(0)
  const timers = useRef(new Map<number, ReturnType<typeof setTimeout>>())

  const dismiss = useCallback((id: number) => {
    const t = timers.current.get(id)
    if (t) clearTimeout(t)
    timers.current.delete(id)
    setItems((list) => list.filter((x) => x.id !== id))
  }, [])

  const push = useCallback(
    (tone: ToastTone, title: string, description?: ReactNode) => {
      nextId.current += 1
      const id = nextId.current
      setItems((list) => [...list, { id, tone, title, description }].slice(-MAX_TOASTS))
      timers.current.set(
        id,
        setTimeout(() => dismiss(id), DURATION_MS[tone])
      )
    },
    [dismiss]
  )

  useEffect(() => {
    const map = timers.current
    return () => map.forEach((t) => clearTimeout(t))
  }, [])

  const api = useMemo<ToastApi>(
    () => ({
      success: (title, description) => push('success', title, description),
      info: (title, description) => push('info', title, description),
      warning: (title, description) => push('warning', title, description),
      danger: (title, description) => push('danger', title, description)
    }),
    [push]
  )

  return (
    <ToastContext.Provider value={api}>
      {children}
      {items.length > 0 &&
        createPortal(
          <ToastStack>
            {items.map((t) => (
              <Toast
                key={t.id}
                tone={t.tone}
                title={t.title}
                description={t.description}
                onClose={() => dismiss(t.id)}
              />
            ))}
          </ToastStack>,
          document.body
        )}
    </ToastContext.Provider>
  )
}
