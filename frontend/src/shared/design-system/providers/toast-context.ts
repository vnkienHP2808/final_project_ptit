import { createContext, useContext, type ReactNode } from 'react'

export type ToastTone = 'success' | 'info' | 'warning' | 'danger'

export type ToastApi = Record<ToastTone, (title: string, description?: ReactNode) => void>

export const ToastContext = createContext<ToastApi | null>(null)

/** Hiện toast: success/info/warning tự tắt sau 4 s, danger sau 6 s; tối đa 4 toast cùng lúc */
export function useToast(): ToastApi {
  const api = useContext(ToastContext)
  if (!api) throw new Error('useToast phải dùng bên trong <ToastProvider>')
  return api
}
